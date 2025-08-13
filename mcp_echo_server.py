# mcp_echo_server.py
# 간단한 교육용 MCP WebSocket 서버 (에코 툴 1개)
# - 표준 MCP 메시지 스타일(JSON-RPC)을 매우 최소로 흉내낸 예제
# - 실서비스용으로는 공식 SDK 사용 권장(권한, 에러 처리, 스펙 준수 등)

import asyncio
import json
import websockets
from websockets.exceptions import ConnectionClosed

HOST = "127.0.0.1"
PORT = 8787

# 간단한 ID 발생기
def next_id():
    i = 0
    while True:
        i += 1
        yield i

id_gen = next_id()

async def handle(ws):
    # 클라이언트(Claude Desktop)가 보낸 요청에 따라 분기
    try:
        async for message in ws:
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                # JSON 아닐 때 무시
                continue

            # JSON-RPC 형식 가정
            method = data.get("method")
            rpc_id = data.get("id")

            # 1) initialize (클라이언트가 서버 기능 파악)
            if method == "initialize":
                # 최소 capabilities만 응답
                result = {
                    "serverInfo": {"name": "demo-echo", "version": "0.0.1"},
                    "capabilities": {
                        "tools": {
                            "listChanged": True
                        }
                    }
                }
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": rpc_id, "result": result}))

                # tools/listChanged 이벤트 송신(선택)
                # Claude Desktop이 툴 목록을 다시 가져가도록 유도
                await ws.send(json.dumps({
                    "jsonrpc": "2.0",
                    "method": "tools/listChanged",
                    "params": {}
                }))

            # 2) tools/list (서버가 제공하는 툴 목록)
            elif method == "tools/list":
                tools = [{
                    "name": "echo",
                    "description": "Echo back the input text.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string", "description": "Text to echo"}
                        },
                        "required": ["text"]
                    }
                }]
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": tools}}))

            # 3) tools/call (툴 호출)
            elif method == "tools/call":
                params = data.get("params", {})
                tool_name = params.get("name")
                arguments = params.get("arguments", {})
                call_id = params.get("id") or next(id_gen)

                if tool_name == "echo":
                    text = arguments.get("text", "")
                    # MCP 규격에 맞춰 "content"에 결과를 담아 응답(형식 단순화)
                    result = {
                        "content": [{
                            "type": "text",
                            "text": f"[echo] {text}"
                        }]
                    }
                else:
                    result = {
                        "isError": True,
                        "content": [{"type": "text", "text": f"Unknown tool: {tool_name}"}]
                    }

                await ws.send(json.dumps({
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "result": result
                }))

            # 기타 메서드는 간단히 무시 or 빈 응답
            else:
                if rpc_id is not None:
                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": rpc_id, "result": {}}))
    except ConnectionClosed:
        pass

async def main():
    async with websockets.serve(handle, HOST, PORT):
        print(f"MCP demo server running on ws://{HOST}:{PORT}")
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
