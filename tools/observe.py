#!/usr/bin/env python3

import asyncio
import json
import sys
import uuid
import time
import os
import websockets

CHUNK_MAX_LINES = int(os.getenv("CHUNK_MAX_LINES", "10"))
CHUNK_MAX_SECONDS = float(os.getenv("CHUNK_MAX_SECONDS", "5.0"))
WS_URL = os.getenv("SUBAGENT_WS", "ws://127.0.0.1:8765/ingest")

async def send_chunk(ws, lines, cmd, correlation, stream_name):
    """Send a chunk of log lines to the subagent"""
    if not lines:
        return
        
    event = {
        "event_id": str(uuid.uuid4()),
        "source": f"observe://{stream_name}",
        "ts": time.time(),
        "kind": "process.log",
        "payload": {
            "lines": lines,
            "cmd": cmd,
            "stream": stream_name
        },
        "importance": 0.5,
        "fingerprint": "",
        "correlation_key": correlation
    }
    await ws.send(json.dumps(event))

async def main():
    if len(sys.argv) < 2:
        print("Usage: observe <command...>", file=sys.stderr)
        sys.exit(1)

    correlation = f"proc#{uuid.uuid4().hex[:8]}"
    cmd = " ".join(sys.argv[1:])
    
    print(f"Starting observation of: {cmd}")
    print(f"Correlation key: {correlation}")
    
    try:
        proc = await asyncio.create_subprocess_exec(
            *sys.argv[1:], 
            stdout=asyncio.subprocess.PIPE, 
            stderr=asyncio.subprocess.PIPE
        )
    except FileNotFoundError:
        print(f"Command not found: {sys.argv[1]}", file=sys.stderr)
        sys.exit(1)

    try:
        async with websockets.connect(WS_URL) as ws:
            async def reader(stream, stream_name):
                buf = []
                start_time = time.time()
                
                while True:
                    line = await stream.readline()
                    if not line:
                        break
                        
                    line_text = line.decode().rstrip()
                    print(f"[{stream_name}] {line_text}")  # Echo to console
                    buf.append(f"{stream_name}: {line_text}")
                    
                    # Send chunk if we hit limits
                    elapsed = time.time() - start_time
                    if len(buf) >= CHUNK_MAX_LINES or elapsed >= CHUNK_MAX_SECONDS:
                        await send_chunk(ws, buf, cmd, correlation, stream_name)
                        buf = []
                        start_time = time.time()
                
                # Send remaining lines
                if buf:
                    await send_chunk(ws, buf, cmd, correlation, stream_name)

            # Read both stdout and stderr concurrently
            await asyncio.gather(
                reader(proc.stdout, "stdout"),
                reader(proc.stderr, "stderr")
            )
            
            # Wait for process to complete
            exit_code = await proc.wait()
            
            # Send exit event
            exit_event = {
                "event_id": str(uuid.uuid4()),
                "source": "observe://exit",
                "ts": time.time(),
                "kind": "process.exit",
                "payload": {
                    "cmd": cmd,
                    "exit_code": exit_code
                },
                "importance": 0.9 if exit_code != 0 else 0.3,
                "fingerprint": "",
                "correlation_key": correlation
            }
            await ws.send(json.dumps(exit_event))
            
            print(f"Process exited with code: {exit_code}")
            sys.exit(exit_code)
            
    except websockets.exceptions.ConnectionRefused:
        print(f"Could not connect to subagent at {WS_URL}", file=sys.stderr)
        print("Make sure the listening subagent is running first", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())