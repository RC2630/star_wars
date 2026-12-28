import re
import helpers.terminal_util as tu
import helpers.path_util as pu
import helpers.file_util as fu

pwd = tu.run_command("pwd")
files = pu.get_all_files_with_relative(pwd)
regexes: dict[str, str] = {}

for line in fu.read_lines("../meta/regex stats.txt"):
    if "\\b" in line:
        regex = line.split(": ", 1)[1].split(" - ")[0]
        name = line.split(": ", 1)[0].split(" / ")[0].strip().lower()
        assert name not in regexes, name
        regexes[name] = regex

def lacks(*terms: str) -> set[str]:
    result = set()
    for file, path in files.items():
        contents = fu.read_contents(path)
        if all(re.search(term, contents) is None for term in terms):
            result.add(file)
    return result

def get_matches(regex: str) -> dict[str, int]:
    result = {}
    for file in files:
        contents = fu.read_contents(file)
        if (matches := re.findall(regex, contents, re.IGNORECASE)) != []:
            result[file] = len(matches)
    return result

def get_context(regex: str, radius: int = 50) -> None:
    for file in files:
        contents = fu.read_contents(file)
        matches = list(re.finditer(regex, contents, re.IGNORECASE))
        if not matches:
            continue
        print(f"\n{file} ({len(matches)} matches)")
        for i, match in enumerate(matches, 1):
            start = max(0, match.start() - radius)
            end = match.end() + radius
            print(f"\n{i}:\n{contents[start:end]}")