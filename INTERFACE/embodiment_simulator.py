"""Display-only digital human frame adapter for HAI ĐẤT DOTS.

DCL owns capabilities and display limits. This host driver integrates time and
geometry (an animation boundary); it does not infer truth, diagnosis, or life.
Only explicitly synthetic/manual inputs. No sensor, network, audio or persistence.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryStore

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "NEURAL_SYSTEM" / "embodied_human_foundation.dcog"
CAPS = {"avatar.motion.clamp", "avatar.expression.clamp", "avatar.display.regulate"}
DOMAINS = {"general", "engineering", "medicine", "ecology", "culture", "society"}
REGISTERS = {"neutral", "casual", "formal", "technical"}
GESTURES = {"none", "wave", "nod"}
LIMITS = {
    "head_yaw_limit": "avatar.motion.clamp",
    "head_pitch_limit": "avatar.motion.clamp",
    "head_speed_limit": "avatar.motion.clamp",
    "shoulder_limit": "avatar.motion.clamp",
    "elbow_limit": "avatar.motion.clamp",
    "limb_speed_limit": "avatar.motion.clamp",
    "blink_limit": "avatar.expression.clamp",
    "jaw_limit": "avatar.expression.clamp",
    "breathing_limit": "avatar.display.regulate",
    "resource_limit": "avatar.display.regulate",
    "frame_step_limit": "avatar.display.regulate",
}


def load_dcl_limits(path: Path = POLICY) -> tuple[dict[str, float], str]:
    """Compile original DCL and read the display-only reflex register from DCVM.

    Never invoke a hardware capability. The host interprets these named numeric
    ceilings only for the renderer, not an arbitrary string trigger expression.
    """
    ir = lower_to_ir(parse_dcl(path.read_text(encoding="utf-8")))
    if ir.unit_name != "embodied_human_foundation":
        raise ValueError("Unexpected DCL body policy unit.")
    audit = AuditLog()
    vm = DclVirtualMachine(evidence=EvidenceRegistry(),
        memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
        audit=audit)
    report = vm.execute_dcb(compile_to_dcb(ir))
    banks = report.banks
    node = banks.g_bank_nodes.get("virtual_body_renderer", {})
    if (not report.halted_cleanly or not audit.verify_integrity()
            or banks.g_bank_commands or node.get("node_class") != "display_only_virtual_body"
            or set(node.get("granted_caps", [])) != CAPS
            or set(node.get("declared_caps", [])) != CAPS
            or node.get("trust_status") != "active"
            or set(banks.g_bank_reflexes) != set(LIMITS)):
        raise ValueError("DCL body policy is not the supported display-only profile.")
    vals = {}
    for name, cap in LIMITS.items():
        ref = banks.g_bank_reflexes[name]
        val = ref.get("limit")
        if ref.get("capability") != cap or ref.get("risk_class") != "R4":
            raise ValueError(f"Unsupported DCL reflex: {name}")
        if type(val) not in (float, int) or not math.isfinite(val) or val <= 0:
            raise ValueError(f"Invalid engineering limit: {name}")
        vals[name] = float(val)
    # Hard renderer representability boundary, not medical ranges. Manager may
    # tighten the DCL values, never grant the driver capabilities outside these.
    if (any(vals[k] > 1.0 for k in ("blink_limit", "jaw_limit", "resource_limit", "frame_step_limit"))
            or vals["breathing_limit"] > 0.1
            or any(vals[k] > 180 for k in ("head_yaw_limit", "head_pitch_limit", "shoulder_limit", "elbow_limit"))
            or any(vals[k] > 360 for k in ("head_speed_limit", "limb_speed_limit"))):
        raise ValueError("DCL policy exceeds renderer capability.")
    return vals, ir.ir_digest


def _number(value, low: float, high: float, label: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label}: expected finite value {low}..{high}")
    return float(value)


def _optional(value, low: float, high: float, label: str) -> Optional[float]:
    return None if value is None else _number(value, low, high, label)


def _clamp(v, low, high):
    return max(low, min(high, v))


def _approach(previous, target, max_step):
    return previous + _clamp(target - previous, -max_step, max_step)


@dataclass(frozen=True)
class SceneInput:
    """All inputs are authored synthetic values, not camera/mic/biometrics."""
    origin: str = "simulated"
    domain: str = "general"
    register: str = "neutral"
    light: Optional[float] = None
    noise: Optional[float] = None
    local_hour: Optional[float] = None  # simulated hour, not device time
    workload: float = 0.0
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    attention: bool = False
    speaking: bool = False
    speech_open: float = 0.0  # supplied visual driver, not inferred from sound here
    gesture: str = "none"
    visible: bool = True
    reduced_motion: bool = False
    emergency_stop: bool = False


@dataclass(frozen=True)
class BodyFrame:
    elapsed_s: float
    origin: str
    policy_digest: str
    domain: str
    register: str
    mode: str
    perceived_light: Optional[float]
    perceived_noise: Optional[float]
    day_phase: Optional[str]
    energy: float
    head_yaw_deg: float
    head_pitch_deg: float
    shoulder_deg: float
    elbow_deg: float
    blink: float
    jaw_open: float
    breathing_scale: float
    authority: str = "display_only"
    calibration: str = "engineering_simulation_not_biology"


class BodySimulator:
    """Deterministic negative-feedback-inspired visual resource model.

    The unitless energy reserve is a rendering/animation workload proxy, not
    metabolism. Domain/register are explicit presentation context only. No
    changes to evidence, authorization or memory occur during ticks.
    """
    def __init__(self, policy: Path = POLICY) -> None:
        self.limits, self.digest = load_dcl_limits(policy)
        self.energy = self.limits["resource_limit"]
        self.elapsed = 0.0
        self.yaw = self.pitch = self.shoulder = self.elbow = 0.0
        self.stopped = False

    def resume(self) -> None:
        """Explicit operator action. Never resume on a hidden-tab/scene change."""
        self.stopped = False

    def step(self, scene: SceneInput, dt: float = 0.05) -> BodyFrame:
        lim = self.limits
        dt = _number(dt, 0.000001, lim["frame_step_limit"], "dt")
        if scene.origin not in {"simulated", "manual"}:
            raise ValueError("Only synthetic or explicitly manual inputs are accepted.")
        if scene.domain not in DOMAINS or scene.register not in REGISTERS or scene.gesture not in GESTURES:
            raise ValueError("Choose a declared domain, register and gesture.")
        for field in ("attention", "speaking", "visible", "reduced_motion", "emergency_stop"):
            if type(getattr(scene, field)) is not bool:
                raise ValueError(f"{field} must be boolean.")
        light = _optional(scene.light, 0, 1, "light")
        noise = _optional(scene.noise, 0, 1, "noise")
        hour = _optional(scene.local_hour, 0, 24, "local_hour")
        if hour == 24:
            hour = 0.0
        load = _number(scene.workload, 0, 1, "workload")
        gx = _number(scene.gaze_x, -1, 1, "gaze_x")
        gy = _number(scene.gaze_y, -1, 1, "gaze_y")
        speech = _number(scene.speech_open, 0, 1, "speech_open")

        # Stop is latched; no implicit recovery due to a new input frame.
        self.stopped = self.stopped or scene.emergency_stop
        self.elapsed += dt
        phase = None if hour is None else ("day" if 6 <= hour < 18 else "night")
        quiet = self.stopped or not scene.visible or scene.reduced_motion
        if quiet:
            self.yaw = self.pitch = self.shoulder = self.elbow = 0.0
            # No activity while stopped. Energy is not a reward for user attention.
            if not self.stopped:
                self.energy += dt * 0.18 * (lim["resource_limit"] - self.energy)
            mode = "stopped" if self.stopped else "rest"
            blink = jaw = 0.0
            breathing = 1.0
        else:
            # Negative feedback: load consumes visual resource, idle recovers to
            # ceiling. Rates are engineering knobs, not physiological values.
            self.energy += dt * (0.18 * (1.0 - load) * (lim["resource_limit"] - self.energy) - 0.12 * load)
            self.energy = _clamp(self.energy, 0.0, lim["resource_limit"])
            reserve = self.energy / lim["resource_limit"]
            scale = 0.35 + 0.65 * reserve
            # Dim/uncertain context reduces only nonessential idle movement.
            # Unknown is not guessed zero. No system truth depends on expression.
            ambient = 1.0 if light is None else 0.7 + 0.3 * light
            day_scale = 0.8 if phase == "night" else 1.0
            pose_yaw = gx * lim["head_yaw_limit"] * scale
            pose_pitch = gy * lim["head_pitch_limit"] * scale
            if scene.gesture == "nod":
                pose_pitch += math.sin(self.elapsed * 7) * 0.3 * lim["head_pitch_limit"] * scale
            shoulder_target = (0.75 + 0.12 * math.sin(self.elapsed * 8)) * lim["shoulder_limit"] * scale if scene.gesture == "wave" else 0.0
            elbow_target = (0.7 + 0.13 * math.sin(self.elapsed * 8)) * lim["elbow_limit"] * scale if scene.gesture == "wave" else 0.0
            self.yaw = _approach(self.yaw, _clamp(pose_yaw, -lim["head_yaw_limit"], lim["head_yaw_limit"]), lim["head_speed_limit"] * dt)
            self.pitch = _approach(self.pitch, _clamp(pose_pitch, -lim["head_pitch_limit"], lim["head_pitch_limit"]), lim["head_speed_limit"] * dt)
            self.shoulder = _approach(self.shoulder, shoulder_target, lim["limb_speed_limit"] * dt)
            self.elbow = _approach(self.elbow, elbow_target, lim["limb_speed_limit"] * dt)
            # Rendering loops only, not biometrics/medical normal ranges.
            blink_phase = self.elapsed % 3.8
            blink = lim["blink_limit"] * math.sin(math.pi * blink_phase / 0.16) if blink_phase < 0.16 else 0.0
            jaw = _clamp(speech, 0.0, lim["jaw_limit"]) if scene.speaking else 0.0
            breathing = 1 + lim["breathing_limit"] * ambient * day_scale * math.sin(self.elapsed * (1.3 + 0.7 * load))
            mode = "speaking" if scene.speaking else ("attention" if scene.attention else "idle")
        self.energy = _clamp(self.energy, 0.0, lim["resource_limit"])
        return BodyFrame(self.elapsed, scene.origin, self.digest, scene.domain, scene.register, mode,
                         light, noise, phase, self.energy, self.yaw, self.pitch,
                         self.shoulder, self.elbow, blink, jaw, breathing)


def demo_frames() -> list[BodyFrame]:
    sim = BodySimulator()
    scenarios = (
        (20, SceneInput(domain="general", local_hour=9, light=0.8)),
        (40, SceneInput(domain="engineering", register="technical", attention=True, gaze_x=0.7, workload=0.8, gesture="wave", local_hour=9)),
        (20, SceneInput(domain="medicine", register="formal", speaking=True, speech_open=0.6, local_hour=13)),
        (20, SceneInput(domain="ecology", visible=False, local_hour=22)),
        (1, SceneInput(emergency_stop=True)),
        (1, SceneInput(domain="culture", speaking=True, speech_open=0.9)),
    )
    return [sim.step(scene) for count, scene in scenarios for _ in range(count)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthetic DCL virtual human frames; not a medical or biological simulation")
    parser.add_argument("--all-frames", action="store_true", help="Export all demo frames as JSON")
    args = parser.parse_args()
    frames = demo_frames()
    selected = frames if args.all_frames else [frames[i] for i in (19, 59, 79, 99, 100, 101)]
    print(json.dumps([asdict(f) for f in selected], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
