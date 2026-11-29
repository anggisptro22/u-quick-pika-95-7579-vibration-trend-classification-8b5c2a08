import os
import json
import subprocess

input_dir = "/tmp/vibtest/in"
output_dir = "/tmp/vibtest/out"
os.makedirs(input_dir, exist_ok=True)
os.makedirs(output_dir, exist_ok=True)

# Test 1: Modest operating-level step (1.0 -> 1.8)
timestamps1 = [float(i) for i in range(30)]
values1 = [1.0] * 15 + [1.8] * 15
with open(os.path.join(input_dir, "modest_step.in"), "w", encoding="utf-8") as f:
    f.write(json.dumps({"timestamps": timestamps1, "values": values1}) + "\n")

# Test 2: Genuine floor split (0.01 -> 1.5)
timestamps2 = [float(i) for i in range(30)]
values2 = [0.01] * 15 + [1.5] * 15
with open(os.path.join(input_dir, "genuine_floor.in"), "w", encoding="utf-8") as f:
    f.write(json.dumps({"timestamps": timestamps2, "values": values2}) + "\n")

env = os.environ.copy()
env["MAKEFUN_INPUT_DIR"] = input_dir
env["MAKEFUN_OUTPUT_DIR"] = output_dir

res = subprocess.run(["python3", "main.py"], env=env, capture_output=True, text=True)
print("EXIT CODE:", res.returncode)

for fn in sorted(os.listdir(output_dir)):
    if fn.endswith(".out"):
        with open(os.path.join(output_dir, fn), encoding="utf-8") as f:
            print(fn, ":", f.read().strip())
