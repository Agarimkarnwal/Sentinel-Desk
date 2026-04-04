import os
import re

html_path = r"c:\Users\91636\.picoclaw\sentinel-desk\templates\index.html"
with open(html_path, "r", encoding="utf-8") as f:
    html = f.read()

# Split HTML by <!DOCTYPE html>
parts = re.split(r'(?i)(<!DOCTYPE\s+html>)', html)

# parts contains: [preamble, "<!DOCTYPE html>", block1, "<!DOCTYPE html>", block2, ...]
blocks = []
current = ""
for i in range(1, len(parts), 2):
    blocks.append(parts[i] + parts[i+1])

dest_dir = r"c:\Users\91636\.picoclaw\sentinel-desk\templates"
created = []

# Define standard names based on index since Stitch exports uniformly
names = ["dashboard", "policies", "pipeline", "vault", "logs"]

for i, block in enumerate(blocks):
    if i < len(names):
        name = names[i]
    else:
        name = f"page_{i}"
    
    filename = f"{name}.html"
    out_path = os.path.join(dest_dir, filename)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(block)
    created.append(filename)

print("Split completed. Created files: " + ", ".join(created))
