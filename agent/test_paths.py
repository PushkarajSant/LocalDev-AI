from core.playbook_engine import PlaybookEngine
e = PlaybookEngine()
e.load_playbooks()
text = r'delete "F:\all fils are in this folder\AutoCAD 2013 64-BIT"'
m = e.match(text)
print("Match:", m.playbook_name if m else "NONE")
print("Params:", m.params if m else "{}")
