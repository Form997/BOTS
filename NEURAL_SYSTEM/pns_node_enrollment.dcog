# HAI DAT DOTS — Peripheral Node Enrollment & Least-Privilege Policy (Written in DCL 0.2)
# Enforces CNS Spec §7.11: declared capabilities != granted capabilities.

unit pns_node_enrollment v0.2.0 {
    signal enroll_req : identity from "hd-dots:node:env-sensor-07" @internal;

    # Node declares camera + mic + temp_read, but DOTS grants ONLY temp_read (least privilege, FND-011).
    node env_sensor_07
        class "edge_environment_node"
        declare ["sensor.temp.read", "sensor.camera.stream", "sensor.mic.stream"]
        grant ["sensor.temp.read"]
        trust active;

    claim enroll_obs := "Node env-sensor-07 requested enrollment with 3 declared capabilities"
        state observed
        from [enroll_req]
        conf 1.0;

    memory enrollment_record
        class procedural
        scope "scope:pns"
        important true
        := "Enrolled env-sensor-07 with least-privilege grant [sensor.temp.read]; camera and mic remain disabled.";
}
