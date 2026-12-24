"""Bounded direct-shell Overleaf push guard; not a network security boundary."""
import os
from pathlib import Path
import re
import subprocess

from .paths import absolute


MESSAGE = ("Overleaf uploads require explicit PI approval for the exact prepared plan. "
           "Use scripts/overleaf_sync.py prepare, show the preview, then run its standalone "
           "push command only after that PI instruction. Direct Git pushes are blocked.")


def _overleaf(value):
    return "overleaf" in value.casefold()


def _git_output(options, args, cwd):
    environment = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    environment["GIT_TERMINAL_PROMPT"] = "0"
    try:
        result = subprocess.run(["git", *options, *args], cwd=cwd, env=environment,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=2, check=False)
        return result.stdout.decode(errors="replace") if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def denial(shell, cwd, root):
    for original in shell.commands:
        args = list(original)
        # Common executable wrappers; opaque shell programs remain a host boundary.
        while args and ("=" in args[0] or Path(args[0]).name in {"env", "command", "exec", "nohup", "sudo"}):
            args.pop(0)
            while args and args[0].startswith("-"):
                args.pop(0)
        if not args:
            continue
        if args[0] == "cd" and len(args) == 2:
            cwd = absolute(args[1], cwd)
            continue
        position = 0
        if re.fullmatch(r"python(?:3(?:\.\d+)?)?", Path(args[0]).name):
            position = 1
            while position < len(args) and args[position].startswith("-"):
                option = args[position]
                if option in {"-c", "-m", "-"}:
                    break  # Opaque programs are outside this recognizer.
                position += 2 if option in {"-W", "-X"} else 1
        if len(args) > position and Path(args[position]).name == "overleaf_sync.py" and "push" in args:
            if (not shell.standalone
                    or args != list(original)
                    or absolute(args[position], cwd) != root / "scripts/overleaf_sync.py"):
                return MESSAGE + " Run the project helper without chaining, wrappers or expansion."
        if Path(args[0]).name != "git":
            continue
        options, index, workdir = [], 1, cwd
        while index < len(args) and args[index].startswith("-"):
            option = args[index]
            options.append(option)
            if option in {"-C", "-c", "--git-dir", "--work-tree", "--config-env"}:
                index += 1
                if index >= len(args):
                    break
                options.append(args[index])
                if option == "-C":
                    workdir = absolute(args[index], workdir)
            elif option.startswith("-C") and len(option) > 2:
                workdir = absolute(option[2:], workdir)
            index += 1
        if index >= len(args) or args[index] not in {"push", "send-pack"}:
            continue
        tail = args[index + 1:]
        if any(_overleaf(value) for value in tail + options) or _overleaf(str(workdir.relative_to(root)) if workdir.is_relative_to(root) else str(workdir)):
            return MESSAGE
        remote = None
        skip = False
        for value in tail:
            if skip:
                skip = False
                continue
            if value.startswith("--repo="):
                remote = value.split("=", 1)[1]
                break
            if value == "--repo":
                # Handled as the next ordinary operand.
                continue
            if value in {"--receive-pack", "--exec", "-o", "--push-option"}:
                skip = True
            elif not value.startswith("-"):
                remote = value
                break
        if remote:
            urls = _git_output(options, ["remote", "get-url", "--push", "--all", remote], cwd)
            if not urls:
                urls = _git_output(options, ["ls-remote", "--get-url", remote], cwd)
                # ls-remote only resolves fetch rewrites. Check matching push rules
                # as well, without contacting a server or creating a temporary remote.
                rules = _git_output(options, ["config", "-z", "--get-regexp",
                                               r"^url\..*\.(insteadof|pushinsteadof)$"], cwd)
                for record in rules.split("\0"):
                    if "\n" not in record:
                        continue
                    key, prefix = record.split("\n", 1)
                    replacement = key[4:].rsplit(".", 1)[0]
                    if prefix and remote.startswith(prefix) and _overleaf(replacement):
                        return MESSAGE
        else:
            # No explicit target: conservatively inspect configured remote URLs.
            urls = _git_output(options, ["config", "--get-regexp", r"^remote\..*\.(url|pushurl)$"], cwd)
            remotes = _git_output(options, ["remote"], cwd).splitlines()
            urls += "\n".join(_git_output(options, ["remote", "get-url", "--push", "--all", name], cwd)
                               for name in remotes)
        if _overleaf(urls):
            return MESSAGE
    return ""
