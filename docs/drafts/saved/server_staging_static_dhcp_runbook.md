# Server Staging: Network Addressing & Static DHCP Reservations

## 1. Architectural Rationale: Router Reservation vs. Host Static Binding

For local infrastructure services hosting critical workloads, assigning a persistent IP address is mandatory to prevent service breakage when DHCP leases expire or interfaces rebind.

* **Preferred Path (DHCP Reservation):** The router assigns a fixed IP address based on the server's network interface MAC address. The server remains configured for standard DHCP (`dhcp4: true`), providing central management, clean DNS integration, and avoiding IP conflicts.
* **Secondary / Fallback Path (Host-Side Static Assignment):** Used when router administration is inaccessible or lacks static lease capability. It carries a risk of duplicate IP assignment if the chosen IP overlaps with the dynamic DHCP pool.

## 2. Dynamic Interface & MAC Discovery

Retrieve exact network interface names and hardware addresses dynamically across Linux environments:

```bash
# Display active network interfaces, IP addresses, and MACs
ip -br link show

# Exact MAC address extraction for primary non-loopback interface
ip link show | grep -E 'link/ether' | awk '{print $2}' | head -n 1
```

## 3. Netplan Fallback Configuration (`/etc/netplan/01-netcfg.yaml`)

When static host addressing is required on Ubuntu/Debian server systems using Netplan, configure explicit fallback settings and secure system permissions.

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

### Permission Hardening & Staging Pipeline

Apply strict file permissions (`0600`) to prevent unauthorized reading or modification of network configurations:

```bash
# Secure netplan configuration permissions
sudo chmod 600 /etc/netplan/01-netcfg.yaml
sudo chown root:root /etc/netplan/01-netcfg.yaml

# Test and apply Netplan configuration with automatic rollback on error
sudo netplan try --timeout 120
sudo netplan apply
```

## 4. Platform-Specific Router Reservation Procedures

| Router Platform | Navigation Path | Key Settings / Steps |
| :--- | :--- | :--- |
| **Google Home / Nest Wi-Fi** | Google Home App → Settings → Advanced Networking → Reservation | Select device MAC address → Assign target IP address → Save |
| **TP-Link (Archer / Deco)** | Advanced → Network → DHCP Server → Address Reservation | Click **Add** → Enter MAC Address and Reserved IP Address → Enable → Save |
| **ASUSWRT** | LAN → DHCP Server | Enable **Manual Assignment** → Select MAC address → Assign IP → Click `+` → Apply |
| **Netgear Nighthawk** | Advanced → Setup → LAN Setup | Under **Address Reservation**, click **Add** → Select device radio button → Apply |
| **Ubiquiti UniFi** | Unifi Network Controller → Client Devices → [Select Server] | Settings → Network → Check **Fixed IP** → Assign IP → Apply Changes |
| **pfSense / OPNsense** | Services → DHCP Server → [Interface] | Scroll to **DHCP Static Mappings** → Click **Add** → Enter MAC and IP → Save & Apply |

## 5. Verification & Troubleshooting Runbook

Execute systematic connectivity checks to confirm routing stability and interface binding:

```bash
# Verify assigned IP address
ip addr show scope global

# Check gateway routing path
ip route show default

# Test local gateway and outbound WAN ICMP reachability
ping -c 4 $(ip route show default | awk '{print $3}')
ping -c 4 1.1.1.1

# Resolve external domain to verify DNS pipeline
nslookup google.com
```
