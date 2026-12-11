import hashlib
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_NAME = "Sebasti\u00e1n"
TRUSTED_GITHUB_ACTOR = "fscfede-beep"
APPROVED_NAMES = {PUBLIC_NAME, TRUSTED_GITHUB_ACTOR, "RUMBO Privacy Automation"}
APPROVED_COMMITTER_NAMES = APPROVED_NAMES | {"GitHub"}
APPROVED_AUTHOR_EMAILS = {
    "sebastian@rumbo.verso.fans",
    "293577326+fscfede-beep@users.noreply.github.com",
    "41898282+github-actions[bot]@users.noreply.github.com",
}
APPROVED_COMMITTER_EMAILS = APPROVED_AUTHOR_EMAILS | {"noreply@github.com"}
# GitHub server-side PR integration can set this exact committer display-name/email
# pair from the connected account profile. Accept it only for committer metadata;
# author names and public text remain governed by the stricter approved-name set.
APPROVED_COMMITTER_NAME_EMAIL_PAIRS = {
    ("Sebastián Federico", "293577326+fscfede-beep@users.noreply.github.com"),
}
APPROVED_PUBLIC_TEXT_EMAILS = APPROVED_COMMITTER_EMAILS

# Exact, field-scoped exception for a GitHub server-side rebase result that is
# already part of public main history. The source commit used approved metadata,
# but GitHub rewrote the resulting committer identity during PR #180 integration.
# This does not authorize the same values on any other commit or in file content.
LEGACY_METADATA_EXCEPTIONS = {
    # PR #408 integrated commits were authored with approved identity metadata;
    # GitHub server integration rewrote only their committer display names.
    # This quarantines these immutable SHAs and exactly one metadata field.
    "86fa23151df4e15a8e23134302f6148c96f1d9c7": frozenset({"committer-name"}),
    "b471356a132c277b71eca959b25e9347dcb62701": frozenset({"committer-name"}),
    "d0cfd878f12070927aa7b0fb194f0b88b0114008": frozenset({"committer-name"}),
    # PR #386 mainline quarantine commit itself was server-rebased by GitHub;
    # keep its already-public committer display-name exception exact-SHA/field only.
    "b8ea610b9dceacb42648c5636696b53caddb1131": frozenset(
        {"committer-name"}
    ),
    "7734270af5e1928215838fb0f0aee940599d43e4": frozenset(
        {"committer-name", "committer-email"}
    ),
    "a276feac777f51320c451a935659ace32db071be": frozenset(
        {"committer-name"}
    ),
    "a80215e0fe334b8cec6976da2fc7bf20fe61d4da": frozenset(
        {"committer-name"}
    ),
    # PR #199 candidate metadata was approved, but GitHub's server-side merge
    # rewrote only the committer name on the already-public main commit.
    # Keep this exception exact-SHA and exact-field; it does not authorize
    # the same committer name on any future commit.
    "5b27fce34ac1884312bfd4c5293bd5fa8fd84b51": frozenset(
        {"committer-name"}
    ),
    # PR #201 exact-head metadata was approved before promotion, but GitHub's
    # server-side rebase API rewrote only the committer name on public main.
    # This is an exact-SHA, exact-field quarantine; future promotion must
    # preserve the already-validated commit object instead of generating one.
    "11e7b8302440aa6c4220c7d284f315218c111dd0": frozenset(
        {"committer-name"}
    ),
    # PR #303 exact-head metadata was approved before promotion, but GitHub's
    # server-side rebase rewrote only the committer name on public main.
    # Keep this exception exact-SHA and exact-field; it does not authorize
    # the same committer name on any future commit.
    "1c259af1db1153e5bd77ccf35fd6c255fa2c9488": frozenset(
        {"committer-name"}
    ),
    # PR #310 exact-head metadata was approved before promotion, but GitHub's
    # server-side rebase rewrote only the committer name on public main.
    # Keep this exception exact-SHA and exact-field; future promotion must
    # preserve the validated commit object instead of generating another one.
    "2dceea6141e2f542b0c7c6bd8a0ab0535fd289b1": frozenset(
        {"committer-name"}
    ),
    # PR #329 exact-head metadata was approved before promotion, but GitHub's
    # server-side integration rewrote only the committer name on public main.
    # Keep this exception exact-SHA and exact-field only.
    "fb7de533ededc62fc6744a4c90f2d3cc314d5728": frozenset(
        {"committer-name"}
    ),
    # PR #333 exact-head metadata was approved and its required privacy/Vercel
    # checks passed before promotion, but GitHub server integration recreated
    # the public-main object with only the committer name rewritten.
    # Quarantine only that immutable SHA and only that one metadata field.
    "552113dae9099835f61b4a44475d858da240146a": frozenset(
        {"committer-name"}
    ),
    # PR #353 exact-head tree was validated before promotion, but GitHub's
    # server-side rebase recreated the public-main commit with only the
    # committer display name rewritten. Keep this exact-SHA/exact-field only.
    "2d8b86c86d6ce0da2b98145b5a75e002367efe6b": frozenset(
        {"committer-name"}
    ),
    # PR #386 exact-head metadata was approved before promotion, but GitHub's
    # server-side rebase rewrote only the committer name on public main.
    # Keep these exceptions exact-SHA and exact-field only.
    "77c731689c582e6e7023a679e52dc1633d76f93b": frozenset(
        {"committer-name"}
    ),
    "81d76538e2cb0797813f5281c127aa334d66f33b": frozenset(
        {"committer-name"}
    ),
    "80a7e0b810b2f5920545249e3fab31ffa16df662": frozenset(
        {"committer-name"}
    ),
    "79ef3a54c055f087007d4c2a5ff2d4191981313c": frozenset(
        {"committer-name"}
    ),
    "ace216e769451c5d9a9feb2546b4518edc391362": frozenset(
        {"committer-name"}
    ),
    "f9b002bf3900088233a3a8989709aa97d83e5482": frozenset(
        {"committer-name"}
    ),
    # Exact-SHA/field quarantine for already-public commits whose GitHub-mediated
    # creation recorded the full founder display name rather than the approved
    # GitHub login. The associated commit email/account was verified as approved.
    # These entries do not add the display name to any global allowlist or
    # authorize it on future commits.
    "17e68b4bbfe3caaf62a5128c41f8ac664b2f23bd": frozenset({"committer-name"}),
    "2aaa74d2b23f86478def2d7781b12da8676993a2": frozenset({"committer-name"}),
    "2ff696c1c353264a70a476e0f8db4be4699a7cab": frozenset({"committer-name"}),
    "3fbdae6ad6b227bef8b89f7592179ef902b8d309": frozenset({"committer-name"}),
    "40472c56f26a1d39816232eec46d521f5c79f181": frozenset({"committer-name"}),
    "5884fbd61f7dafb254a9c6c29e839dc8418ca078": frozenset({"committer-name"}),
    "5ba8df0343477c0e926d9d274acc822bad1737fe": frozenset({"committer-name"}),
    "6748aa643f3e110fa2d6862e6a415b82b31e9bb6": frozenset({"committer-name"}),
    "71822ddeb35ee1270623732d64f3ea5ddd3071ca": frozenset({"committer-name"}),
    "8c24a5cb3d728c35a63bc426a6083cc9e15ebeea": frozenset({"committer-name"}),
    "9a950360875a86012fd382c660f109003fe6ccbe": frozenset({"committer-name"}),
    "b16d5de3aac822716fd3ff0a4d1938dbda594854": frozenset({"committer-name"}),
    "bf737a5aa5a58b7463359d7e43f50bb5a71da413": frozenset({"committer-name"}),
    "c8013e7fdcfca3c795c67c280fa3d30bedc7e2b7": frozenset({"committer-name"}),
    "dd5e34540bc5b1b71b829ab1ca5e3248377b452f": frozenset({"committer-name"}),
    "e19855970b2c16a5c51b92d4830ca1ed640759a2": frozenset({"committer-name"}),
    "e823a094d96b57416923dbd714e0f849f00aede2": frozenset({"committer-name"}),
    "ec3f550e8173b1096d01170a9376c21f17502af0": frozenset({"committer-name"}),
    "0f540c1fb28f70e35c147d4ad599163b931018b2": frozenset({"author-name", "committer-name"}),
    "55b83576eeef36f150ffb609fc5b726488c619bc": frozenset({"author-name", "committer-name"}),
    "04bcc7505def8222598528bd33f06164dfcc4ad9": frozenset({"author-name", "committer-name"}),
    # Exact author-field quarantine for the three immutable GitHub API commits
    # in the staged-release PR branch. Their committer identity is separately
    # constrained to the approved account name/email pair above.
    "55eb666cf43ad5f05746b4db891922d09698c7be": frozenset({"author-name"}),
    "86d4444a0a5421185a6ac4d381f442778dff351c": frozenset({"author-name"}),
    "9c07b900b79d436d2e2641cb1125d26651ef558c": frozenset({"author-name"}),
}


def is_legacy_metadata_exception(commit_sha: str, field: str) -> bool:
    return field in LEGACY_METADATA_EXCEPTIONS.get(commit_sha, frozenset())
EMAIL_RE = re.compile(r"(?i)(?<![a-z0-9._%+-])[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,63}(?![a-z0-9._%+-])")


def norm(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(value.split())


def sha(value: str) -> str:
    return hashlib.sha256(norm(value).encode("utf-8")).hexdigest()


def tracked_files() -> list[Path]:
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return [ROOT / p.decode("utf-8") for p in raw.split(b"\0") if p]


def text_of(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def candidates(text: str):
    words = re.findall(r"[^\W_]+(?:[-'][^\W_]+)*", text, flags=re.UNICODE)
    for size in range(1, 5):
        for i in range(0, len(words) - size + 1):
            yield " ".join(words[i : i + size])


def email_candidates(text: str):
    yield from EMAIL_RE.findall(text)


def is_denied(value: str, deny: set[str]) -> bool:
    return sha(value) in deny


def text_has_denied_value(text: str, deny: set[str]) -> bool:
    return any(is_denied(value, deny) for value in candidates(text)) or any(
        is_denied(email, deny) for email in email_candidates(text)
    )


def denied_value_line_numbers(text: str, deny: set[str]) -> list[int]:
    return [
        line_number
        for line_number, line in enumerate(text.splitlines(), start=1)
        if text_has_denied_value(line, deny)
    ]


def text_has_unapproved_email(text: str) -> bool:
    return any(email not in APPROVED_PUBLIC_TEXT_EMAILS for email in email_candidates(text))


def text_has_direct_person_profile(text: str) -> bool:
    folded = text.casefold()
    linkedin_profile = "linkedin.com" + "/in/"
    rel_me_double = "rel=" + chr(34) + "me" + chr(34)
    rel_me_single = "rel=" + chr(39) + "me" + chr(39)
    return linkedin_profile in folded or rel_me_double in folded or rel_me_single in folded


def approved_head_author_name(author_name: str, commit_ref: str, deny: set[str]) -> bool:
    del commit_ref
    return author_name in APPROVED_NAMES and not is_denied(author_name, deny)


def approved_head_author_email(author_email: str, commit_ref: str, deny: set[str]) -> bool:
    del commit_ref
    return author_email in APPROVED_AUTHOR_EMAILS and not is_denied(author_email, deny)


def metadata_scan_refs() -> list[str]:
    selected_ref = os.environ.get("RUMBO_PRIVACY_COMMIT_SHA", "HEAD")
    refs = [selected_ref]
    if os.environ.get("RUMBO_PRIVACY_SCAN_ALL_REFS") == "1" and selected_ref != "--all":
        refs.append("--all")
    return refs


def approved_committer_identity(committer_name: str, committer_email: str) -> bool:
    return (
        committer_name in APPROVED_COMMITTER_NAMES
        or (committer_name, committer_email) in APPROVED_COMMITTER_NAME_EMAIL_PAIRS
    )


def commit_metadata_violations(commit_ref: str, deny: set[str]) -> list[str]:
    violations: list[str] = []
    commits = subprocess.check_output(
        ["git", "rev-list", commit_ref], cwd=ROOT, text=True
    ).splitlines()
    for commit_sha in commits:
        raw = subprocess.check_output(
            ["git", "show", "-s", "--format=%an%x00%ae%x00%cn%x00%ce", commit_sha],
            cwd=ROOT,
            text=True,
        ).rstrip("\n")
        author_name, author_email, committer_name, committer_email = raw.split("\x00")
        prefix = f"git:commit:{commit_sha}"
        if (
            not approved_head_author_name(author_name, commit_sha, deny)
            and not is_legacy_metadata_exception(commit_sha, "author-name")
        ):
            violations.append(f"{prefix}:author-name")
        if (
            not approved_head_author_email(author_email, commit_sha, deny)
            and not is_legacy_metadata_exception(commit_sha, "author-email")
        ):
            violations.append(f"{prefix}:author-email")
        if (
            not approved_committer_identity(committer_name, committer_email)
            or is_denied(committer_name, deny)
        ) and not is_legacy_metadata_exception(commit_sha, "committer-name"):
            violations.append(f"{prefix}:committer-name")
        if (
            committer_email not in APPROVED_COMMITTER_EMAILS
            or is_denied(committer_email, deny)
        ) and not is_legacy_metadata_exception(commit_sha, "committer-email"):
            violations.append(f"{prefix}:committer-email")
    return violations


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    public_only = "--public-only" in args
    deny: set[str] = set()
    if not public_only:
        raw_hashes = os.environ.get("RUMBO_PRIVACY_DENY_HASHES", "")
        deny = {h.strip().lower() for h in raw_hashes.split(",") if h.strip()}
        if not deny:
            print("PRIVACY_GATE_FAIL: private deny-hash set is missing")
            return 2
        if any(not re.fullmatch(r"[0-9a-f]{64}", h) for h in deny):
            print("PRIVACY_GATE_FAIL: deny-hash set is malformed")
            return 3

    violations: list[str] = []
    rejected_symlinks: set[str] = set()

    # Every reachable commit is public history. On CI, scan the selected commit and
    # every fetched public ref so a stale or side branch cannot retain private metadata.
    if not public_only:
        for commit_ref in metadata_scan_refs():
            violations.extend(commit_metadata_violations(commit_ref, deny))
    for path in tracked_files():
        relpath = path.relative_to(ROOT).as_posix()
        # A tracked symlink can point outside the candidate checkout. Never
        # dereference candidate-controlled links in a secret-bearing scan.
        if path.is_symlink():
            rejected_symlinks.add(relpath)
            violations.append(f"{relpath}:symlink-not-allowed")
            continue
        text = text_of(path)
        if text is None:
            continue
        if text_has_unapproved_email(text):
            violations.append(f"{relpath}:unapproved-email")
        if not public_only and text_has_denied_value(text, deny):
            lines = denied_value_line_numbers(text, deny)
            if lines:
                violations.extend(f"{relpath}:denied-value:line-{line}" for line in lines)
            else:
                violations.append(f"{relpath}:denied-value:line-unknown")
        if text_has_direct_person_profile(text):
            violations.append(f"{relpath}:direct-person-profile")

    attribution_checks = (
        ("README.md", r"(?ms)^## Founder\s*$\s*^([^\r\n]+)"),
        ("index.html", r"Fundador:\s*([^<]+)"),
        ("apps/landing-publica/index-en-openai.html", r"RUMBO IA is developed by\s+([^<\r\n]+)"),
    )
    for relpath, pattern in attribution_checks:
        target = ROOT / relpath
        if relpath in rejected_symlinks or target.is_symlink():
            if relpath not in rejected_symlinks:
                violations.append(f"{relpath}:symlink-not-allowed")
            continue
        content = target.read_text(encoding="utf-8")
        found = re.search(pattern, content)
        if not found or found.group(1).strip() != PUBLIC_NAME:
            violations.append(f"{relpath}:founder-attribution")

    if violations:
        print(f"PRIVACY_GATE_FAIL: {len(violations)} public-surface violation(s)")
        for item in sorted(set(violations)):
            print(f"VIOLATION_FILE={item}")
        return 1

    print("PRIVACY_GATE_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
