"""Run from alternate timelines: python ../meta/mind_tricks.py
Or append this module to analysis.py and call scan(files) (omit the __main__ block).
Only standard library modules are needed. Reads Markdown, writes new text files.
"""
import re
from difflib import SequenceMatcher
from pathlib import Path
from tempfile import mkdtemp
from collections import defaultdict

# Keep the original matcher, including its unusual normalization, as a floor.
# Never stop scanning after a match: a weaker early hit can hide a later one.
def original_words(s):
    s = s.casefold().replace("’", "'")
    s = re.sub(r"\b(you|we|i)'(?:re|m)\b", r"\1 are", s)
    s = re.sub(r"\b(you|we|i)'ll\b", r"\1 will", s)
    return re.findall(r"[\w']+", re.sub(r"\bam\b", "are", s))

SWAP = dict(zip("you your yours yourself yourselves i me my mine myself".split(),
                "i my mine myself ourselves you you your yours yourself".split()))

def similar(a, b, threshold):
    m = SequenceMatcher(None, a, b, autojunk=False)
    return m.quick_ratio() >= threshold and m.ratio() >= threshold

def original_hits(text):
    quotes = list(re.finditer(r'["“]([^"“”\n]+)["”]', text))
    tokens = [original_words(q[1]) for q in quotes]
    for i, x in enumerate(tokens):
        if "you" not in x:
            continue
        x = x[x.index("you"):]
        target = [SWAP.get(t, t) for t in x]
        if len(target) < 2:
            continue
        for j in range(i+1, min(i+5, len(tokens))):
            if quotes[j].start() - quotes[i].end() > 700:
                break
            y = tokens[j]
            if not y or x == y:
                continue
            if "i" in y:
                ok = similar(target, y[y.index("i"):], .78)
            else:
                ok = len(y) == 1 and y[0] == target[-1] and target[1] == "are"
            if ok:
                yield quotes[i].start(), quotes[j].end(), "original"

# Neutralize perspective, including object pronouns, plurals and contractions.
def neutral(s):
    s = s.casefold().replace("’", "'")
    s = re.sub(r"\b(i|we|you)'(m|re|ll|ve|d)\b",
               lambda m: m[1]+" "+dict(m="are",re="are",ll="will",
                                        ve="have",d="would")[m[2]], s)
    s = re.sub(r"\b(i|me|you|we|us)\b", "person", s)
    s = re.sub(r"\b(my|mine|your|yours|our|ours)\b", "poss", s)
    s = re.sub(r"\b(myself|yourself|yourselves|ourselves)\b", "self", s)
    s = re.sub(r"\b(am|are)\b", "be", s)
    s = re.sub(r"\b(was|were)\b", "past", s)
    return re.findall(r"[\w']+", s)

DIALOGUE = re.compile(r'''["“«]([^"“”»\n]+)["”»]|(?<!\w)['‘](.+?)['’](?!\w)''')
def echoes(text, threshold=.60, lookahead=10, gap=1800):
    quotes = list(DIALOGUE.finditer(text))
    words = [neutral(q[1] or q[2]) for q in quotes]
    for i, a in enumerate(quotes):
        x = words[i]
        if not x:
            continue
        for j in range(i+1, min(i+1+lookahead, len(quotes))):
            b, y = quotes[j], words[j]
            if b.start() - a.end() > gap:
                break
            if not y:
                continue
            if x == y:
                yield a.start(), b.end(), "repeat"
            elif "person" in x and "person" in y and similar(
                    x[x.index("person"):], y[y.index("person"):], threshold):
                yield a.start(), b.end(), "echo"
            elif (similar(x, y, threshold) or
                  (len(y) == 1 and y[0] == x[-1])):
                yield a.start(), b.end(), "partial"

CUES = {
    "named": r"mind[-‐‑–—\s]*tricks?|(?:jedi|force|mental|telepathic|subconscious)[-‐‑–—\s]+(?:persua\w*|suggest\w*|nudge\w*|command\w*|compuls\w*|influenc\w*|manipulat\w*|push\w*)|mind[-\s]*(?:control\w*|manipulat\w*)|weak[-\s]*(?:minded|willed)",
    "mental": r"(?:nudg|brush|press|reach|influenc|touch|push|prob|project|plant|implant|slip|twist|bend|compel|insinuat|suggest|invad|enter|penetrat|alter|manipulat)\w*.{0,100}?\b(?:mind\w*|thoughts?|consciousness|will|suggestion|memories|memory|presence|awareness|perception)",
    "gesture": r"(?:wav|sweep|swept|flick|mov|rais|lift|extend|held|hold|pass|gestur|lower|stretch|point|turn|draw|drew|twirl|curl)\w*.{0,55}?\b(?:hands?|fingers?|palms?|wrists?)|(?:hands?|fingers?|palms?|wrists?)\b.{0,45}?\b(?:wav|sweep|swept|flick|mov|rais|lift|extend|pass|gestur|lower|twitch)\w*|(?:small|slight|subtle|gentle|casual|lazy|familiar)\s+(?:wave|gesture|motion|flick)",
    "reaction": r"(?:eyes?|gaze|expression|face|voice|posture|features)\b.{0,60}?\b(?:glaz|unfocus|vacant|blank|distant|soften|relax|slack|flat|monotone|cloud|haz|daz)\w*|blankly|mechanically|robotically|automatically|obediently|monotonously|absently|in a trance|as if in a dream|without (?:thinking|question|resistance)",
    "suggestion": r"(?:you(?:['’]ll|['’]re|\s+(?:will|shall|want|need|should|must|are going|do not need|don['’]t need))|we (?:can|may) (?:go|pass)|move along|these (?:are not|aren['’]t)|(?:the )?force\b.{0,70}?\b(?:voice|words?|tone|suggestion|command)|(?:voice|words?|tone|command)\b.{0,70}?\bforce)",
}
PATTERNS = {k: re.compile(r"\b(?:"+v+r")\b", re.I|re.S) for k,v in CUES.items()}

def hits(text):
    yield from original_hits(text)
    yield from echoes(text)
    for label, rx in PATTERNS.items():
        for m in rx.finditer(text):
            yield m.start(), m.end(), label

def windows(text, radius=240):
    """Merge overlaps without truncating any matching dialogue or its context."""
    merged = []
    for a,b,label in sorted(hits(text)):
        lo, hi = max(0,a-radius), min(len(text),b+radius)
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1],hi)
            merged[-1][2].add(label)
        else:
            merged.append([lo,hi,{label}])
    return merged

def passages(text, radius=240):
    end = 0
    for lo,hi,labels in windows(text,radius):
        if lo > end:
            yield max(0,end-radius), min(len(text),lo+radius), "4-rest", set()
        if labels & {"original","named","mental"} or len(labels) >= 2:
            tier = "1-first"
        elif labels & {"echo","repeat","partial"}:
            tier = "2-dialogue"
        else:
            tier = "3-cues"
        yield lo,hi,tier,labels
        end = hi
    if end < len(text):
        yield max(0,end-radius),len(text),"4-rest",set()

def scan(files, output=r"C:\Royal Cannon 2630\ONE GIANT FOLDER\Miscellaneous", batch_size=12000, radius=240):
    """files maps relative display names to paths. All tiers are always written."""
    if batch_size < 2000 or not 0 <= radius < batch_size//4:
        raise ValueError("Use batch_size >= 2000 and 0 <= radius < batch_size/4")
    folder = Path(mkdtemp(prefix="mind-tricks-", dir=output))
    buffers, counts = defaultdict(str), defaultdict(int)
    def flush(tier):
        counts[tier] += 1
        path = folder / f"{tier}-{counts[tier]:03d}.txt"
        path.write_text(buffers[tier], encoding="utf-8")
        buffers[tier] = ""
    for name,path in sorted(files.items()):
        text = Path(path).read_text(encoding="utf-8-sig")
        for lo,hi,tier,labels in passages(text,radius):
            while lo < hi:
                stop = min(hi,lo+batch_size-500)
                header = f"\n--- {name} | chars {lo}:{stop} | {', '.join(sorted(labels)) or 'coverage'} ---\n"
                chunk = header + text[lo:stop] + "\n"
                if buffers[tier] and len(buffers[tier])+len(chunk)>batch_size:
                    flush(tier)
                buffers[tier] += chunk
                if stop == hi:
                    break
                lo = stop - 2*radius
    for tier in sorted(buffers):
        if buffers[tier]:
            flush(tier)
    print(folder.resolve())
    print(len(files), "files scanned. Batches:", dict(sorted(counts.items())))
    return folder

if __name__ == "__main__":
    root = Path.cwd()
    paths = {p.relative_to(root).as_posix():p for p in root.rglob("*.md")}
    if not paths:
        raise SystemExit("Run from the folder containing your timeline Markdown files.")
    scan(paths)
