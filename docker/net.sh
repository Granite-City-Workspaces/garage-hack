#!/bin/sh
# Holds the sandbox's network open, and keeps the sandbox off whatever local network you are on.
# Without this, code in the sandbox could reach real speakers, TVs and printers near you.
# Allowed: the internet, name lookups, and replies to your own browser. Blocked: every private address.
# If the block can't be set, this stops, and so does the rest of the sandbox.
set -eu
iptables -F OUTPUT
iptables -A OUTPUT -o lo -j ACCEPT
iptables -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -p udp --dport 53 -j ACCEPT
iptables -A OUTPUT -p tcp --dport 53 -j ACCEPT
for private in 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 100.64.0.0/10 169.254.0.0/16 224.0.0.0/4 255.255.255.255; do
  iptables -A OUTPUT -d "$private" -j REJECT
done
if [ -s /proc/net/if_inet6 ] && grep -qv ' lo$' /proc/net/if_inet6; then
  ip6tables -F OUTPUT
  ip6tables -A OUTPUT -o lo -j ACCEPT
  ip6tables -A OUTPUT -p ipv6-icmp -j ACCEPT
  ip6tables -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
  ip6tables -A OUTPUT -d fc00::/7 -j REJECT
  ip6tables -A OUTPUT -d fe80::/10 -j REJECT
fi
touch /tmp/ready
echo "Local network blocked."
exec sleep infinity
