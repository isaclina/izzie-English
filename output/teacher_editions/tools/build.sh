#!/bin/bash
# usage: build.sh N "label"
cd /tmp/claude-0/s/960280650974/scratchpad/work && NODE_PATH=$(npm root -g) python3 render.py $1 2>&1 | tail -1 || exit 1
cd /workspace/izzie-English && git add output/teacher_editions && git commit -qm "Add teacher edition: $2

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_015bh4sYFmaYFGp8Aj8rtTnk" && (git push -q origin claude/upbeat-mccarthy-ppirmw 2>&1 | grep -v '^remote' ; true)
