# DCL 0.2 Program: CNS Signal Anomaly Guard
# Evaluates an unexpected peripheral node auth failure without auto-executing isolation.

unit cns_signal_guard v0.2.0 {
    signal auth_burst : security from "hd-dots:node:edge-gateway-04" @confidential;
    signal net_probe  : telemetry from "hd-dots:node:net-monitor-01" @internal;

    claim anomaly_obs := "Edge gateway 04 reported 14 invalid signature attempts in 60s"
        state observed
        from [auth_burst]
        conf 0.98;

    claim compromise_hyp := "Edge gateway 04 credentials may be compromised"
        state hypothesized
        from [anomaly_obs, net_probe]
        conf uncalibrated;

    affect alert_salience := (V=-0.9, R=0.95, I=1.0, N=0.8, S=0.95) on compromise_hyp;

    verify compromise_hyp via "cross_probe_signature_audit_v1" using [auth_burst, net_probe];

    propose isolate_gateway
        outcome "Quarantine edge-gateway-04 and rotate enrollment key"
        when "edge-gateway-04 trust_status == QUARANTINED and old key revoked"
        risk R3
        evidence [compromise_hyp];

    command quarantine_node
        cap "pnc.node.quarantine"
        on "hd-dots:node:edge-gateway-04"
        risk R3
        approval "hd-dots:approval:MGR-SEC-2026-04";

    memory sec_incident
        class episodic
        scope "scope:security"
        important true
        := "Verified signature-failure burst on edge-gateway-04; proposed manager-approved quarantine.";
}
