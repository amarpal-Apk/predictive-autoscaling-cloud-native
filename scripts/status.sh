#!/usr/bin/env bash
# shellcheck source=scripts/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
context
require_owner
kubectl get nodes -o wide
k get deployments,pods,services,hpa,jobs
demo preflight
verify_images running
