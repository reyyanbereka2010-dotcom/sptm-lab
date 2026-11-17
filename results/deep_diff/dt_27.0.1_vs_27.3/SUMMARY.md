# Deep DeviceTree diff: 27.0.1 vs 27.3beta

| paths only 27.0.1 | 17 |
| paths only 27.3beta | 264 |
| paths with prop add/remove/change | 74 |
| security-ish prop changes | 20 |

Artifacts: `dt_prop_changes.json`, `dt_paths_only_*.txt`.

## Security-ish property changes

### `/device-tree/arm-io/dart-ane`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['bypass-15', 'dapf-instance-0', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'manual-availability', 'page-size', 'sid', 'sid-count', 'vm-base', 'vm-reserve', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-aop`
- added: `['dapf-instance-0', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'retention', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-apcie0`
- added: `['dart-options', 'error-reflector', 'ignore-secondary', 'instance', 'interrupt-parent', 'interrupts', 'manual-availability', 'page-size', 'protection-granularity', 'reg', 'sid', 'sid-count', 'vm-base', 'vm-offset', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name']`

### `/device-tree/arm-io/dart-apcie1`
- added: `['dart-options', 'error-reflector', 'ignore-secondary', 'instance', 'interrupt-parent', 'interrupts', 'manual-availability', 'page-size', 'protection-granularity', 'reg', 'sid', 'sid-count', 'vm-base', 'vm-offset', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name']`

### `/device-tree/arm-io/dart-apr`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['clamp-tlimits', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'sid', 'sid-count', 'trans-idle-timeout', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-avd`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-ave`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['allow-mixed-bypass-mode', 'bypass-15', 'dapf-instance-1', 'dart-options', 'dual-vc-llt-workaround-1', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'remap', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-dcp`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['apf-bypass-15', 'bypass-15', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'remap', 'retention', 'retention-force-quiesce', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-disp0`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['apf-bypass-15', 'bypass-15', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'real-time', 'retention', 'retention-force-quiesce', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-dispgrt`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['apf-bypass-15', 'bypass-15', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'real-time', 'retention', 'retention-force-quiesce', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-isp`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['bypass-15', 'dapf-instance-0', 'dart-options', 'dual-vc-llt-workaround-0', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'manual-availability', 'page-size', 'real-time', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-jpeg0`
- removed: `['dead-mappings']`
- added: `['dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-jpeg1`
- removed: `['dead-mappings']`
- added: `['dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-pmp`
- added: `['dapf-instance-0', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'n-apfs-instance-0', 'page-size', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-rsm`
- added: `['dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'manual-availability', 'page-size', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-scaler`
- removed: `['iomd-cache-size', 'iomd-cache-ttl']`
- added: `['dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'manual-availability', 'page-size', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-sep`
- added: `['allow-vm-reserve-mapping', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'retention', 'sid', 'sid-count', 'txm-secure-channel-base', 'txm-secure-channel-size', 'vm-base', 'vm-reserve', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-sio`
- removed: `['allow-subpage-mapping']`
- added: `['bypass-15', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/arm-io/dart-usb`
- removed: `['allow-subpage-mapping']`
- added: `['apf-bypass-0', 'apf-bypass-3', 'dart-options', 'error-reflector', 'instance', 'interrupt-parent', 'interrupts', 'page-size', 'protection-granularity', 'sid', 'sid-count', 'vm-base', 'vm-size']`
- changed: `['AAPL,phandle', 'compatible', 'device_type', 'name', 'reg']`

### `/device-tree/chosen`
- added: `['#address-cells', 'allow-ap-nonce-retrieval', 'amfi-allows-trust-cache-load', 'amfi-only-platform-code', 'backing-color', 'backing-glass-material', 'board-id', 'boot-manifest-hash', 'boot-nonce', 'boot-type', 'bootp-response', 'certificate-production-status', 'certificate-security-mode', 'chip-id', 'cl4-entropy', 'consistent-debug-root', 'cover-glass-material', 'coverglass-color', 'cryptex1-certificate-format', 'cryptex1-key-scheme', 'crypto-hash-method', 'cs-system-policy', 'darwinos-security-environment', 'darwinos-userspace-reboot', 'debug-enabled', 'development-cert', 'die-id', 'disable-accessory-firmware', 'disable-av-content-protection', 'disable-transport-rm', 'display-boot-rotation', 'display-corner-radius', 'display-rotation', 'display-scale', 'dram-vendor', 'dram-vendor-id', 'effective-production-status-ap', 'effective-production-status-sep', 'effective-security-mode-ap', 'effective-security-mode-sep', 'enclosure-material', 'ephemeral-storage', 'firmware-version', 'gid-aes-key', 'host-os-information', 'housing-color', 'image4-cert-type', 'image4-supported', 'isp-horizon', 'mac-address-bluetooth0', 'mac-address-ethernet0', 'mac-address-ethernet1', 'mac-address-wifi0', 'marketing-hardware-behavior', 'marketing-software-behavior', 'max-env-partition', 'max-env-var-data-size', 'max-env-var-name-size', 'mix-n-match-prevention-status', 'nvram-bank-count', 'nvram-bank-size', 'nvram-current-bank', 'nvram-proxy-data', 'osenvironment', 'production-cert', 'protected-data-access', 'random-seed', 'repair-environment', 'repair-history', 'repair-status', 'root-matching', 'secure-boot', 'secureboot-certificate-format', 'secureboot-key-scheme', 'sepfw-load-at-boot', 'sidp-rom-manifest-hash', 'software-behavior', 'software-bundle-version', 'system-trusted', 'txm-secure-channel', 'uid-aes-key', 'unique-chip-id', 'unique-device-id', 'unrestricted-subsystem-root', 'use-recovery-securityd']`
- changed: `['AAPL,phandle', 'name']`
