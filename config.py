import os
from color import dim, yellow, cyan, red

MAX_TOOL_ITERATIONS = 250
TOOL_TIMEOUT = 240
MAX_OUTPUT = 524288

BASE = os.environ.get("HARNESS_URL", "http://192.168.1.11:2001/v1")   # API base URL
MODEL = os.environ.get("HARNESS_MODEL", "Qwen4-35B-A3B")              # model to talk to
KEY = os.environ.get("HARNESS_KEY", "dummy")                          # bearer token

FORMAT_THINK = dim
FORMAT_TOOL  = yellow
FORMAT_INPUT = cyan
FORMAT_ERROR = red
