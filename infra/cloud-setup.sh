#!/bin/bash
# The setup script of the cloud environment that Constellate's build sessions run in.
#
# The owner gives this file to the environment once (infra/README.md, "Build sessions in the
# cloud"). It runs as root on a new Ubuntu machine, after the clone and before Claude starts. What
# it leaves on the disk is kept for later sessions, which skip it, so it installs what the machine
# lacks. What a checkout needs is `ready.py`'s, which the start hook runs in every session; it runs
# here too when the checkout is in reach, so that the agents are there before Claude looks for them.
#
# A part that fails never stops the session. What each one said is in the log.
# No secret belongs here or in the environment.

set -u
LOG=/var/log/constellate-setup.log

python_3_13() {
    command -v python3.13 && return
    export UV_PYTHON_INSTALL_DIR=/opt/python UV_PYTHON_PREFERENCE=only-managed
    uv python install 3.13 || return
    # A script and not a link: an environment made through a link looks for the standard library
    # beside the link, and does not start.
    printf '#!/bin/sh\nexec "%s" "$@"\n' "$(uv python find 3.13)" > /usr/local/bin/python3.13
    chmod 755 /usr/local/bin/python3.13
}

plain_python() { # the name the hooks and the scripts are started by
    command -v python || ln -s "$(command -v python3)" /usr/local/bin/python
}

postgres_17() { # the image compose.yaml runs
    docker info > /dev/null 2>&1 || service docker start
    docker pull --quiet postgres:17-alpine
}

checkout() {
    local at
    for at in "$PWD" "$PWD"/*/ /home/user/*/; do
        # Only one that belongs to this user: files of root's would lock the session's user out.
        if [ -O "$at/infra/ready.py" ]; then
            python "$at/infra/ready.py"
            return
        fi
    done
    echo "none of this user's in reach of $PWD: left to the start hook"
}

part() {
    echo "== $1"
    if "$1"; then echo "$1: done, $SECONDS s"; else echo "$1: FAILED, $SECONDS s"; fi
}

{
    part python_3_13
    part plain_python
    part postgres_17
    part checkout
} 2>&1 | tee "$LOG"
exit 0
