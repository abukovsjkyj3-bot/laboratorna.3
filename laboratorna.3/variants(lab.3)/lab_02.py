"""Лабораторна робота 3. Задача 2: правила robots.txt.

Правила — у student.md (розділ 7, задача 2) та в картці вашого варіанта.
Відкриті тести: pytest tests/test_lab_02.py
"""

from __future__ import annotations


def _match_rule(pattern: str, path: str) -> tuple[bool, int] | None:
    """Перевіряє, чи підходить шаблон шляху з robots.txt до конкретного path.

    Повертає (matched, specificity_len) або None, якщо шаблон не збігається.
    Підтримує суфікс '$' та підстановки '*'.
    """
    if not pattern:
        return None

    anchored_end = pattern.endswith("$")
    body = pattern[:-1] if anchored_end else pattern

    # Розбиваємо шаблон на частини по '*'
    parts = body.split("*")
    pos = 0

    for idx, part in enumerate(parts):
        if not part:
            continue
        if idx == 0:
            # До першої '*' збіг має починатися з початку шляху
            if not path.startswith(part):
                return None
            pos = len(part)
        else:
            found = path.find(part, pos)
            if found == -1:
                return None
            pos = found + len(part)

    if anchored_end and pos != len(path):
        return None

    # Довжина шаблону як базова міра специфічності (як у правилах Google/RFC для robots.txt)
    specificity = len(body)
    return True, specificity


def _select_group(groups: list[dict], agent: str) -> dict | None:
    """Обирає групу правил для вказаного user-agent."""
    target = (agent or "").strip().lower()
    wildcard_group: dict | None = None

    for grp in groups:
        agents = grp.get("agents", [])
        for a in agents:
            a_norm = a.strip().lower()
            if a_norm == "*":
                if wildcard_group is None:
                    wildcard_group = grp
            elif a_norm and a_norm in target:
                return grp

    return wildcard_group


def robots_policy(text: str, agent: str, paths: list) -> dict:
    """Повертає {"allowed": {шлях: bool}, "delay": float | None, "sitemaps": [...]}."""
    groups: list[dict] = []
    current_group: dict | None = None
    seen_directive_in_group = False
    sitemaps: list[str] = []

    for raw_line in (text or "").splitlines():
        # Відкидаємо коментарі після '#' і зайві пробіли
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue

        directive, value = line.split(":", 1)
        directive = directive.strip().lower()
        value = value.strip()

        if directive == "sitemap":
            if value and value not in sitemaps:
                sitemaps.append(value)
            continue

        if directive == "user-agent":
            if current_group is None or seen_directive_in_group:
                current_group = {
                    "agents": [],
                    "rules": [],  # (kind: 'allow'|'disallow', pattern: str, order: int)
                    "delay": None,
                }
                groups.append(current_group)
                seen_directive_in_group = False
            if value:
                current_group["agents"].append(value)
            continue

        if current_group is None:
            continue

        seen_directive_in_group = True

        if directive in ("allow", "disallow"):
            current_group["rules"].append((directive, value, len(current_group["rules"])))
        elif directive in ("crawl-delay", "request-rate"):
            if directive == "crawl-delay":
                try:
                    current_group["delay"] = float(value)
                except ValueError:
                    pass

    chosen = _select_group(groups, agent)
    allowed: dict[str, bool] = {}
    delay: float | None = chosen["delay"] if chosen else None
    rules = chosen["rules"] if chosen else []

    for p in paths or []:
        path_str = str(p)
         # Якщо правил немає, за замовчуванням дозволено
        if not rules:
            allowed[path_str] = True
            continue

        # Порожній Disallow "" означає "нічого не заборонено"
        best_match: tuple[int, int, str] | None = None  # (specificity, -order, kind)
        for kind, pattern, order in rules:
            if kind == "disallow" and pattern == "":
                continue
            matched = _match_rule(pattern, path_str)
            if matched is not None:
                _, spec = matched
                candidate = (spec, -order, kind)
                if best_match is None or candidate[:2] > best_match[:2]:
                    best_match = candidate

        if best_match is None:
            allowed[path_str] = True
        else:
            allowed[path_str] = best_match[2] == "allow"

    return {
        "allowed": allowed,
        "delay": delay,
        "sitemaps": sitemaps,
    }
