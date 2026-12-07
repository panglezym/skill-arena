"""Deterministic integration fixture. No model or network calls."""
import json, re, sys
req=json.load(sys.stdin)
vocab={label:[label] for label in ('billing','login','cancellation')}
for label, hints in re.findall(r'^- (\w+): (.+)$',req['skill'],re.M):
    vocab[label].extend(hints.split(', '))
words=set(re.findall(r'[a-z]+',req['input'].lower()))
print(json.dumps({'labels':[tag for tag,hints in vocab.items() if words.intersection(hints)]}))
