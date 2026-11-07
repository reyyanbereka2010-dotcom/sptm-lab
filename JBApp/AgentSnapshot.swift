import Foundation
import UIKit

/// Machine-readable app state for operators, scripts, and AI agents.
enum AgentSnapshot {
    static func json(agent: Agent) -> String {
        let dict: [String: Any] = [
            "schema": "spby.agent.v1",
            "app": "SPBYHelper",
            "device_name": UIDevice.current.name,
            "machine": DeviceView.machineID,
            "ios_version": UIDevice.current.systemVersion,
            "uid": Int(getuid()),
            "euid": Int(geteuid()),
            "gid": Int(getgid()),
            "ssh": [
                "port": Int(Agent.sshPort),
                "listening": agent.sshRunning,
            ],
            "sptm_channel": [
                "port": Int(Agent.defaultPort),
                "serving": agent.isServing,
            ],
            "campaign": [
                "status": agent.status,
                "hit_count": agent.hitCount,
                "root_elevated": agent.rootElevated,
                "is_racing": agent.isRacing,
                "is_running_jb": agent.isRunning,
            ],
            "ui_automation": [
                "tab_env": "SPBY_TAB",
                "tabs": ["campaign", "console", "findings", "device"],
                "launch_args": ["-decmpfs"],
            ],
            "remote": [
                "ssh_command_template": "ssh -p \(Agent.sshPort) spby@<PHONE_IP>",
                "iproxy": "iproxy \(Agent.sshPort) \(Agent.sshPort)",
                "sptm_host": "python3 sptm_jb.py --app-host <PHONE_IP>",
            ],
            "journal_path": AppLog.journalPath,
        ]
        guard let data = try? JSONSerialization.data(withJSONObject: dict, options: [.sortedKeys, .prettyPrinted]),
              let s = String(data: data, encoding: .utf8) else {
            return "{\"error\":\"snapshot_encode_failed\"}"
        }
        return s
    }
}
