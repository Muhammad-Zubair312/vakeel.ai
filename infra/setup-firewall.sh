#!/bin/bash
# Host firewall for a production Vakeel.ai VM — run once on the actual
# server (this is a reference script, not something CI/docker-compose
# invokes automatically; every cloud provider's VM ships ufw or an
# iptables-compatible equivalent, but none of them let a container
# provision the host firewall from the inside).
#
# Only 22 (SSH), 80, and 443 are open from the internet — Postgres/Neo4j/
# Redis/ChromaDB are never host-exposed in docker-compose.prod.yml (see its
# header comment), so they don't need firewall rules of their own; Docker's
# own iptables integration already keeps container-to-container traffic on
# the internal compose network regardless of these host rules.
#
# If your cloud provider has a security-group / firewall product (AWS
# Security Groups, GCP firewall rules, DigitalOcean Cloud Firewalls, etc.),
# prefer configuring the same 22/80/443-only policy there instead — it's
# enforced upstream of the VM and survives a compromised host. Use this
# script for bare-metal/VPS providers without that layer.
set -euo pipefail

if ! command -v ufw >/dev/null 2>&1; then
    echo "ufw not found — this script targets Debian/Ubuntu. On other" >&2
    echo "distros, apply the equivalent iptables/nftables/firewalld rules:" >&2
    echo "  allow: 22/tcp, 80/tcp, 443/tcp" >&2
    echo "  default: deny incoming, allow outgoing" >&2
    exit 1
fi

ufw default deny incoming
ufw default allow outgoing

ufw allow 22/tcp comment "SSH"
ufw allow 80/tcp comment "HTTP (nginx, redirects to HTTPS)"
ufw allow 443/tcp comment "HTTPS (nginx)"

ufw --force enable
ufw status verbose
