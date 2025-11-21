
import asyncio
import hashlib
import time
from typing import Any, Dict


class TaskRunner:
    """
    Glue layer between the uplink, telemetry system, Merkle builder and ROS2 bridge.

    v2.6 adds a little more structure:

    - the runner registers the robot at startup
    - it sends heartbeats while idle or working
    - it interprets a simple "kind" field on tasks to drive behaviour
    - it applies a basic safety policy when the coordinator goes away
    """

    def __init__(self, uplink, telemetry, merkle, signer, cfg, ros_bridge) -> None:
        self.uplink = uplink
        self.telemetry = telemetry
        self.merkle = merkle
        self.signer = signer
        self.cfg = cfg
        self.ros = ros_bridge

        self._last_contact: float = time.time()

    async def _heartbeat_loop(self) -> None:
        """
        Periodically send heartbeats so the coordinator can track liveness.
        """
        while True:
            try:
                await self.uplink.heartbeat()
                self._last_contact = time.time()
            except Exception:
                # Heartbeat failures are used by the safety layer, but do
                # not crash the agent.
                pass
            await asyncio.sleep(5.0)

    async def _behaviour_for_task(self, task: Dict[str, Any]) -> None:
        """
        Execute a very small behaviour based on task["payload"]["kind"].

        This is intentionally primitive but already illustrates how
        different task types could map to different robot actions.
        """
        payload = task.get("payload") or {}
        kind = payload.get("kind", "default")

        # Default behaviour: short forward motion.
        if kind == "default":
            if hasattr(self.ros, "command_velocity"):
                self.ros.command_velocity(0.2, 0.0)
                await asyncio.sleep(1.0)
                self.ros.command_velocity(0.0, 0.0)
            return

        if kind == "patrol":
            # Two short forward pulses.
            if hasattr(self.ros, "command_velocity"):
                for _ in range(2):
                    self.ros.command_velocity(0.15, 0.0)
                    await asyncio.sleep(0.8)
                    self.ros.command_velocity(0.0, 0.0)
                    await asyncio.sleep(0.4)
            return

        if kind == "spot_check":
            # Rotate in place a little, as if scanning the environment.
            if hasattr(self.ros, "command_velocity"):
                self.ros.command_velocity(0.0, 0.5)
                await asyncio.sleep(0.6)
                self.ros.command_velocity(0.0, 0.0)
            return

        # Unknown kind: do nothing movement wise but still collect telemetry.
        return

    async def run_loop(self) -> None:
        """
        Main loop: register robot once, then repeatedly claim and run tasks.
        """
        # Initial registration.
        label = getattr(self.cfg.robot, "label", "") if getattr(self.cfg, "robot", None) else ""
        try:
            caps = list(getattr(getattr(self.cfg, "robot", None) or {}, "capabilities", []))
            await self.uplink.register_robot(label=label, capabilities=caps)
        except Exception:
            # Non-fatal at startup; the robot can still try to work.
            pass

        # Start heartbeat in the background.
        asyncio.create_task(self._heartbeat_loop())

        while True:
            try:
                pk = self.signer.pubkey()
                task = await self.uplink.next_task(pk)
                if task is None:
                    # No task at the moment; idle briefly.
                    await asyncio.sleep(1.0)
                    continue

                # Run behaviour for task type.
                await self._behaviour_for_task(task)

                # Drain telemetry batch, build Merkle tree and submit root.
                batch_size = getattr(
                    getattr(self.cfg, "telemetry", None) or {}, "batch_size", 16
                )
                try:
                    n = int(batch_size)
                except Exception:
                    n = 16

                leaves = await self.telemetry.drain(n=n)
                root_hex, tree = self.merkle.build(leaves)
                leaf_hashes = [hashlib.sha256(l).hexdigest() for l in leaves]

                await self.uplink.submit_root(task, root_hex, leaf_hashes)
                _ = await self.uplink.get_proof(task["id"], 0)

                await asyncio.sleep(0.3)
                await self.uplink.complete(task["id"])
                self._last_contact = time.time()
            except Exception:
                # Safety: if we have been unable to talk to the
                # coordinator for a prolonged period, command a stop.
                timeout = getattr(
                    getattr(self.cfg, "safety", None) or {}, "offline_timeout_secs", 10.0
                )
                if time.time() - self._last_contact > timeout:
                    if hasattr(self.ros, "command_velocity"):
                        try:
                            self.ros.command_velocity(0.0, 0.0)
                        except Exception:
                            pass
                await asyncio.sleep(1.0)
