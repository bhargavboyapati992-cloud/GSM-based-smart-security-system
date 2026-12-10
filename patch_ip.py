with open('ui.html', 'rb') as f:
    text = f.read().decode('utf-8')

text = text.replace("'192.168.115.102'", "'192.168.115.103',\r\n                '192.168.115.102'")
text = text.replace("list.push('http://192.168.115.102:5000/stream.mjpg');", "list.push('http://192.168.115.103:5000/stream.mjpg');\r\n            list.push('http://192.168.115.102:5000/stream.mjpg');")

with open('ui.html', 'wb') as f:
    f.write(text.encode('utf-8'))

print("[OK] ui.html successfully updated with 192.168.115.103!")

