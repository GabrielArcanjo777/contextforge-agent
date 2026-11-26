#!/usr/bin/env bash
# Procura chaves e referências pessoais em TODO o histórico do git.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
padroes='sk-(proj|or-v1)?-?[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z_-]{30,}|BEGIN (RSA|OPENSSH) PRIVATE'
echo "== possíveis chaves (a chave falsa do teste de check_secrets é esperada)"
git log -p --all | grep -n -E "$padroes" || echo "(nada)"
echo "== caminhos locais e links de afiliado"
git log -p --all | grep -n -i -E '[A-Z]:\\\\(Users|MESMO)|s\.shopee|tiktok' || echo "(nada)"
