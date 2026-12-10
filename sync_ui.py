with open("index.html", "r", encoding="utf-8") as f:
    html = f.read()

html = html.replace(
    '<span id="rgbPolarityText">RGB: Anode</span>',
    '<span id="rgbPolarityText">RGB: Cathode</span>'
)
html = html.replace(
    'let isCommonAnode = true;',
    'let isCommonAnode = false;'
)

with open("index.html", "w", encoding="utf-8") as f:
    f.write(html)

print("index.html updated to default RGB: Cathode.")

