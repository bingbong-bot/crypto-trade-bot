#!/bin/bash
# Creates an SSH key on this Mac (if you don't have one) and copies the PUBLIC half to the clipboard.
# The public key is safe to paste into DigitalOcean. The private half never leaves your Mac.
[ -f ~/.ssh/id_ed25519 ] || ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -C "kalshi-bot"
pbcopy < ~/.ssh/id_ed25519.pub
cp ~/.ssh/id_ed25519.pub "$(dirname "$0")/ssh_public_key.txt"   # public half only, safe to share
echo "Public SSH key copied to clipboard:"
cat ~/.ssh/id_ed25519.pub
