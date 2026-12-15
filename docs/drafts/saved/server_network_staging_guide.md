# Server Network Staging Guide

Guide and execute network interface addressing, static router DHCP reservations, and hardened host static fallbacks (Netplan) for local Linux servers.

## When to Use

* Setting up persistent local IP addresses for self-hosted services (e.g., Media Servers, DNS, Storage).
* Configuring router DHCP static lease reservations across vendor interfaces.
* Implementing fallback local static IP configurations on Ubuntu/Debian using Netplan with strict file permission hardening.
* Mitigating SSH lockouts during network reconfigurations.

## 1. Architectural Rationale

For core infrastructure services, assigning a persistent IP address is mandatory to prevent service breakage and lost network connectivity across dynamic DHCP lease renewals.

* **Primary Method (Router DHCP Reservation):** The router assigns a fixed IP tied to the server's MAC address. The server retains standard DHCP client settings while obtaining a deterministic IP.
* **Secondary Protection (Host Static Fallback):** Configured directly on the host interface via Netplan as a safety measure if DHCP services are unavailable or unresponsive.

## 2. Interface Discovery & Verification

Before modifying router leases or network configurations, identify the target interface, current IPv4 address, and interface MAC address.

### Linux Network Audit Commands

```bash
# Identify default routing interface and current IP
ip route show default | awk '{print "Interface:", $5, "| Gateway:", $3}'

# Retrieve interface MAC address
ip link show $(ip route show default | awk '{print $5}') | grep link/ether | awk '{print "MAC Address:", $2}'

# Combined inspection script
python3 -c "
import socket, fcntl, struct
def get_net_info(ifname='eth0'):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        ip = socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, struct.pack('256s', ifname[:15].encode('utf-8')))[20:24])
        mac = ':'.join(['%02x' % b for b in fcntl.ioctl(s.fileno(), 0x8927, struct.pack('256s', ifname[:15].encode('utf-8')))[18:24]])
        return ip, mac
    except Exception as e:
        return None, str(e)

import netifaces
for iface in netifaces.interfaces():
    if iface != 'lo':
        addrs = netifaces.ifaddresses(iface)
        if netifaces.AF_INET in addrs and netifaces.AF_LINK in addrs:
            print(f'Interface: {iface} | IP: {addrs[netifaces.AF_INET][0][\"addr\"]} | MAC: {addrs[netifaces.AF_LINK][0][\"addr\"]}')
"
```

## 3. Router Configuration Workflows

Assign static DHCP reservations using the target MAC address in the vendor-specific router administration interface.

| Router Vendor | Administration Path | Action |
| :--- | :--- | :--- |
| **Google Home / Nest** | Settings > Network & General > Advanced Networking > DHCP IP reservations | Click `+`, select device MAC, input static IP. |
| **TP-Link** | Advanced > Network > DHCP Server > Address Reservation | Click `Add`, enter MAC Address and desired IP address. |
| **ASUS WRT** | LAN > DHCP Server | Enable `Manually Assigned IP around the DHCP list`, add MAC & IP. |
| **Netgear** | Advanced > Setup > LAN Setup | Under `Address Reservation`, click `Add`, select MAC & IP. |
| **UniFi Network** | Client Devices > [Select Server] > Settings | Enable `Fixed IP`, assign network and IP address. |
| **pfSense / OPNsense** | Services > DHCP Server > [Interface] | Scroll to `DHCP Static Mappings`, click `Add`, enter MAC & IP. |

## 4. Hardened Netplan Fallback Configuration

When configuring static networking directly on the host system (Ubuntu/Debian using systemd-networkd / Netplan), maintain strict file permissions to protect configuration integrity.

### Implementation Steps

1. **Locate or create netplan configuration file:**
   `/etc/netplan/01-netcfg.yaml` or `/etc/netplan/50-cloud-init.yaml`

2. **Define Configuration Syntax:**

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    eth0:
      dhcp4: no
      addresses:
        - 192.168.1.100/24
      routes:
        - to: default
          via: 192.168.1.1
      nameservers:
        addresses:
          - 1.1.1.1
          - 8.8.8.8
```

3. **Permissions Hardening:**
   Netplan configuration files contain structural network details and must be restricted to root access.

```bash
# Secure file ownership and permissions
sudo chown root:root /etc/netplan/*.yaml
sudo chmod 600 /etc/netplan/*.yaml
```

4. **Safe Testing and Application:**
   Always use `netplan try` when applying network changes over remote SSH connections to ensure automatic rollback on failure.

```bash
# Test configuration with automated 120-second rollback safety timer
sudo netplan try

# Apply validated configuration permanently
sudo netplan apply
```

## 5. Defensive Staging Checklist

* [ ] Verified physical interface name (e.g., `eth0`, `enp3s0`).
* [ ] Recorded MAC address directly from active system parameters.
* [ ] Saved router DHCP static lease reservation matching system MAC address.
* [ ] Hardened `/etc/netplan/*.yaml` file permissions (`chmod 600`, `chown root:root`).
* [ ] Verified remote connectivity post-lease renewal or netplan application using `netplan try`.
