#!/usr/bin/env python3

import os
import sys
import json
import boto3
from pathlib import Path


TOOLS = [
    {
        "name": "read_file",
        "description": "Read the contents of a file at the specified path. Use this when you need to see what's in a file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The path to the file to read"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "list_files",
        "description": "List all files and directories in the specified path. If no path is provided, lists the current directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The directory path to list. Defaults to current directory if not provided."
                }
            }
        }
    },
    {
        "name": "edit_file",
        "description": "Edit an existing file by replacing old_str with new_str. The old_str must match exactly. Fails if the file does not exist.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The path to the file to edit"
                },
                "old_str": {
                    "type": "string",
                    "description": "The exact string to replace"
                },
                "new_str": {
                    "type": "string",
                    "description": "The new string to replace it with"
                }
            },
            "required": ["path", "old_str", "new_str"]
        }
    },
    {
        "name": "write_file",
        "description": "Create a new file with the given content, or overwrite an existing one. Use this to create files that don't exist yet.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The path to the file to write"
                },
                "content": {
                    "type": "string",
                    "description": "The content to write to the file"
                }
            },
            "required": ["path", "content"]
        }
    }
]


def read_file(path: str) -> str:
    if not os.path.isfile(path):
        return f"Error: file '{path}' does not exist"
    with open(path, 'r') as f:
        return f.read()


def list_files(path: str = ".") -> str:
    p = Path(path)
    items = []
    for item in sorted(p.iterdir()):
        prefix = "[DIR] " if item.is_dir() else "[FILE]"
        items.append(f"{prefix} {item.name}")
    return "\n".join(items) if items else "Directory is empty"


def edit_file(path: str, old_str: str, new_str: str) -> str:
    if not os.path.isfile(path):
        return f"Error: file '{path}' does not exist. Use write_file to create it first."

    with open(path, 'r') as f:
        content = f.read()

    if old_str not in content:
        return f"Error: old_str not found in file"

    new_content = content.replace(old_str, new_str, 1)

    with open(path, 'w') as f:
        f.write(new_content)

    return f"Successfully replaced text in {path}"


def write_file(path: str, content: str) -> str:
    with open(path, 'w') as f:
        f.write(content)

    return f"Successfully wrote {len(content)} characters to {path}"


TOOL_FUNCTIONS = {
    "read_file": read_file,
    "list_files": list_files,
    "edit_file": edit_file,
    "write_file": write_file
}


def execute_tool(tool_name: str, tool_input: dict) -> str:
    if tool_name not in TOOL_FUNCTIONS:
        return f"Unknown tool: {tool_name}"

    func = TOOL_FUNCTIONS[tool_name]
    try:
        return func(**tool_input)
    except Exception as e:
        return f"Error: {e}"


class BedrockAgent:
    def __init__(self, model_id=None):
        self.bedrock = boto3.client(
            service_name='bedrock-runtime',
            region_name=os.getenv('AWS_REGION', 'us-east-1')
        )
        self.model_id = model_id or os.getenv('BEDROCK_MODEL_ID', 'eu.anthropic.claude-sonnet-4-5-20250929-v1:0')
        self.conversation_history = []

    def send_message(self, user_message: str = None):
        if user_message:
            self.conversation_history.append({
                "role": "user",
                "content": user_message
            })

        while True:
            request_body = {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 4096,
                "messages": self.conversation_history,
                "tools": TOOLS
            }

            response = self.bedrock.invoke_model(
                modelId=self.model_id,
                body=json.dumps(request_body)
            )

            response_body = json.loads(response['body'].read())

            assistant_message = {
                "role": "assistant",
                "content": response_body['content']
            }
            self.conversation_history.append(assistant_message)

            tool_use_blocks = [
                block for block in response_body['content']
                if block.get('type') == 'tool_use'
            ]

            if not tool_use_blocks:
                text_blocks = [
                    block['text'] for block in response_body['content']
                    if block.get('type') == 'text'
                ]
                return '\n'.join(text_blocks)

            tool_results = []
            for tool_use in tool_use_blocks:
                tool_name = tool_use['name']
                tool_input = tool_use['input']

                print(f"[TYÖKALU] Käytetään: {tool_name}")
                print(f"       Parametrit: {json.dumps(tool_input, indent=2)}")

                result = execute_tool(tool_name, tool_input)

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_use['id'],
                    "content": result
                })

            self.conversation_history.append({
                "role": "user",
                "content": tool_results
            })


def main():
    model_id = sys.argv[1] if len(sys.argv) > 1 else None

    print("Emilin Bedrock Koodi-Agentti")

    agent = BedrockAgent(model_id=model_id)

    print(f"Malli: {agent.model_id}")
    print(f"Sijainti: {os.getenv('AWS_REGION', 'us-east-1')}")
    print("Työkalut: read_file, list_files, edit_file, write_file")
    print("=" * 50)
    print()

    while True:
        user_input = input("\nSinä: ").strip()

        if not user_input:
            continue

        if user_input.lower() in ['exit', 'quit', 'bye']:
            print("Heippa!")
            break

        response = agent.send_message(user_input)
        print(f"\nAgentti: {response}")


if __name__ == "__main__":
    main()
