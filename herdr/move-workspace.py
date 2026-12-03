#!/usr/bin/env python3
"""Move the active workspace (and its worktree group) one sidebar position."""

import json
import os
import socket
import sys


def request(socket_path, method, params):
    payload = {"id": "move-workspace", "method": method, "params": params}
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(5)
        client.connect(socket_path)
        client.sendall((json.dumps(payload) + "\n").encode())
        with client.makefile("rb") as response:
            result = json.loads(response.readline())
    if "error" in result:
        raise RuntimeError(result["error"])
    return result["result"]


def move_params(workspaces, workspace_id, direction):
    active = next(
        (workspace for workspace in workspaces if workspace["workspace_id"] == workspace_id),
        None,
    )
    if active is None:
        raise ValueError("active workspace is no longer available")

    def worktree(workspace):
        return workspace.get("worktree") or {}

    roots = [
        workspace
        for workspace in workspaces
        if not worktree(workspace).get("is_linked_worktree", False)
    ]
    source = active
    repo_key = worktree(active).get("repo_key")
    if worktree(active).get("is_linked_worktree", False):
        source = next(
            (root for root in roots if worktree(root).get("repo_key") == repo_key),
            None,
        )
        if source is None:
            raise ValueError("worktree group has no root workspace")

    position = roots.index(source)
    if direction == "up":
        if position == 0:
            return None
        anchor_position = position - 1
    else:
        if position == len(roots) - 1:
            return None
        anchor_position = position + 2

    workspace_ids = [source["workspace_id"]]
    if repo_key is not None:
        workspace_ids.extend(
            workspace["workspace_id"]
            for workspace in workspaces
            if workspace["workspace_id"] != source["workspace_id"]
            and worktree(workspace).get("repo_key") == repo_key
        )
    params = {"workspace_ids": workspace_ids}
    if anchor_position < len(roots):
        before_workspace_id = roots[anchor_position]["workspace_id"]
        if before_workspace_id in workspace_ids:
            return None
        params["before_workspace_id"] = before_workspace_id
    return params


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("up", "down"):
        raise ValueError("usage: move-workspace.py <up|down>")
    direction = sys.argv[1]
    socket_path = os.environ.get("HERDR_SOCKET_PATH")
    workspace_id = os.environ.get("HERDR_ACTIVE_WORKSPACE_ID")
    if not socket_path or not workspace_id:
        raise ValueError("run this command through a Herdr keybinding")

    workspaces = request(socket_path, "workspace.list", {})["workspaces"]
    params = move_params(workspaces, workspace_id, direction)
    if params is not None:
        request(socket_path, "workspace.move_block", params)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, RuntimeError) as error:
        print(f"move-workspace: {error}", file=sys.stderr)
        sys.exit(1)
