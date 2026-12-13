#!/usr/bin/env bash
# Shared by the mode switch and qualification helpers.
capacity_identity() {
  local node image
  node=$(kubectl get nodes -o json | jq -er '.items | select(length == 1) | .[0].metadata.uid') || return
  image=$(k get pods -l app=order-service -o json | jq -er '
    [.items[] | select(.metadata.deletionTimestamp == null) |
     .status.containerStatuses[]? | select(.name == "order-service" and .ready) | .imageID]
    | unique | select(length == 1) | .[0] | select(length > 0)') || return
  jq -n --arg node "$node" --arg image "$image" '{node_uid:$node,order_image_id:$image}'
}
