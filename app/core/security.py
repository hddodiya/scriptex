"""
app/core/security.py — Security utilities.

Provides password hashing, LaTeX sanitization, and input cleaning.
Framework-independent — no Flask imports.
"""

import re
from typing import Optional
from werkzeug.security import generate_password_hash, check_password_hash


# ── Password Security ─────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    """
    Generate a secure password hash.
    
    Args:
        password: Plain text password
        
    Returns:
        Hashed password string
    """
    return generate_password_hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """
    Verify a password against its hash.
    
    Args:
        password: Plain text password to verify
        password_hash: Stored password hash
        
    Returns:
        True if password matches, False otherwise
    """
    return check_password_hash(password_hash, password)


# ── LaTeX Sanitization ────────────────────────────────────────────────────
# Single-pass regex replacer — prevents double-escaping where sequential
# replacements would re-process characters introduced by earlier steps
# (e.g. the braces in \textbackslash{} getting escaped to \{ and \}).
_LATEX_ESC_MAP: dict[str, str] = {
    '\\': r'\textbackslash{}',
    '&':  r'\&',
    '%':  r'\%',
    '$':  r'\$',
    '#':  r'\#',
    '_':  r'\_',
    '{':  r'\{',
    '}':  r'\}',
    '~':  r'\textasciitilde{}',
    '^':  r'\textasciicircum{}',
}
_LATEX_ESC_RE = re.compile('|'.join(re.escape(k) for k in _LATEX_ESC_MAP))


def escape_latex(text: str) -> str:
    """
    Escape special LaTeX characters in plain text.

    Uses a single-pass regex so that characters introduced by one
    replacement (e.g. the braces in ``\\textbackslash{}``) are never
    re-processed by a later replacement.

    Args:
        text: Plain text to escape

    Returns:
        LaTeX-safe string
    """
    if not text:
        return ''
    return _LATEX_ESC_RE.sub(lambda m: _LATEX_ESC_MAP[m.group()], str(text))


# Symbol map for [[sym:name]] shorthand
# Uses \ensuremath{} so the symbol is safe in both text and math mode
# without leaving bare $ signs that can confuse Pandoc's math parser.
_SYM_MAP = {
    'alpha':    r'\ensuremath{\alpha}',   'beta':     r'\ensuremath{\beta}',
    'gamma':    r'\ensuremath{\gamma}',   'delta':    r'\ensuremath{\delta}',
    'epsilon':  r'\ensuremath{\epsilon}', 'zeta':     r'\ensuremath{\zeta}',
    'eta':      r'\ensuremath{\eta}',     'theta':    r'\ensuremath{\theta}',
    'iota':     r'\ensuremath{\iota}',    'kappa':    r'\ensuremath{\kappa}',
    'lambda':   r'\ensuremath{\lambda}',  'mu':       r'\ensuremath{\mu}',
    'nu':       r'\ensuremath{\nu}',      'xi':       r'\ensuremath{\xi}',
    'pi':       r'\ensuremath{\pi}',      'rho':      r'\ensuremath{\rho}',
    'sigma':    r'\ensuremath{\sigma}',   'tau':      r'\ensuremath{\tau}',
    'upsilon':  r'\ensuremath{\upsilon}', 'phi':      r'\ensuremath{\phi}',
    'chi':      r'\ensuremath{\chi}',     'psi':      r'\ensuremath{\psi}',
    'omega':    r'\ensuremath{\omega}',

    'pm':       r'\ensuremath{\pm}',          'approx':   r'\ensuremath{\approx}',
    'times':    r'\ensuremath{\times}',       'div':      r'\ensuremath{\div}',
    'leq':      r'\ensuremath{\leq}',         'geq':      r'\ensuremath{\geq}',
    'neq':      r'\ensuremath{\neq}',         'inf':      r'\ensuremath{\infty}',
    'eq':       r'\ensuremath{\rightleftharpoons}',
    'arrow':    r'\ensuremath{\rightarrow}',  'rarrow':   r'\ensuremath{\leftarrow}',
    'darrow':   r'\ensuremath{\leftrightarrow}',
    'degree':   r'\textdegree{}',             'percent':  r'\%',
    'micro':    r'\ensuremath{\mu}',          'ohm':      r'\ensuremath{\Omega}',
    'plusminus':r'\ensuremath{\pm}',
}

_TAG_RE = re.compile(r'\[\[(\w+):(.*?)\]\]', re.DOTALL)


def escape_latex_smart(text: str) -> str:
    r"""
    Smart LaTeX escaper for plain-text fields with tag support.
    
    Supported [[tag:value]] shorthand:
        [[chem:H2SO4]]       ->  \ce{H2SO4}
        [[math:x^2 + y]]     ->  $x^2 + y$
        [[sub:2]]            ->  \textsubscript{2}
        [[sup:3]]            ->  \textsuperscript{3}
        [[sym:alpha]]        ->  \textalpha{}
    
    Args:
        text: Plain text with optional tags
        
    Returns:
        LaTeX-safe string with tags processed
    """
    if not text:
        return ''

    text = str(text)

    # Strip null bytes so user input cannot collide with placeholder keys.
    text = text.replace('\x00', '')

    # Extract and protect tags
    holders: dict[str, str] = {}
    _counter = 0

    def _extract_tag(match: re.Match) -> str:
        nonlocal _counter
        key = f'\x00PH{_counter}X\x00'
        _counter += 1
        kind = match.group(1).lower()
        value = match.group(2).strip()

        tag_map: dict[str, str] = {
            'chem': r'\ce{' + sanitize_latex_raw(value) + '}',
            'math': '$' + sanitize_latex_raw(value) + '$',
            'sub':  r'\textsubscript{' + sanitize_latex_raw(value) + '}',
            'sup':  r'\textsuperscript{' + sanitize_latex_raw(value) + '}',
            'sym':  _SYM_MAP.get(value, value),
        }
        holders[key] = tag_map.get(kind, value)
        return key
    
    # Extract tags
    text = _TAG_RE.sub(_extract_tag, text)
    
    # Escape the remaining plain text
    text = escape_latex(text)
    
    # Restore tags
    for key, latex in holders.items():
        text = text.replace(key, latex)
    
    return text


# ── Unicode → LaTeX mapping ──────────────────────────────────────────────
# Characters that pdflatex with T1/lm encoding cannot handle when typed directly.
_UNICODE_TO_LATEX: list[tuple[str, str]] = [
    # Superscripts
    ('⁰', r'\textsuperscript{0}'),
    ('¹', r'\textsuperscript{1}'),
    ('²', r'\textsuperscript{2}'),
    ('³', r'\textsuperscript{3}'),
    ('⁴', r'\textsuperscript{4}'),
    ('⁵', r'\textsuperscript{5}'),
    ('⁶', r'\textsuperscript{6}'),
    ('⁷', r'\textsuperscript{7}'),
    ('⁸', r'\textsuperscript{8}'),
    ('⁹', r'\textsuperscript{9}'),
    ('⁺', r'\textsuperscript{+}'),
    ('⁻', r'\textsuperscript{-}'),
    ('ⁿ', r'\textsuperscript{n}'),
    # Subscripts
    ('₀', r'\textsubscript{0}'),
    ('₁', r'\textsubscript{1}'),
    ('₂', r'\textsubscript{2}'),
    ('₃', r'\textsubscript{3}'),
    ('₄', r'\textsubscript{4}'),
    ('₅', r'\textsubscript{5}'),
    ('₆', r'\textsubscript{6}'),
    ('₇', r'\textsubscript{7}'),
    ('₈', r'\textsubscript{8}'),
    ('₉', r'\textsubscript{9}'),
    ('₊', r'\textsubscript{+}'),
    ('₋', r'\textsubscript{-}'),
    # Greek letters — \ensuremath is safe in text and math mode; avoids the
    # missing-package error from \textlambda, \texttheta, etc. and prevents
    # the bare-$ Pandoc parsing trap.
    ('α', r'\ensuremath{\alpha}'),
    ('β', r'\ensuremath{\beta}'),
    ('γ', r'\ensuremath{\gamma}'),
    ('δ', r'\ensuremath{\delta}'),
    ('ε', r'\ensuremath{\epsilon}'),
    ('ζ', r'\ensuremath{\zeta}'),
    ('η', r'\ensuremath{\eta}'),
    ('θ', r'\ensuremath{\theta}'),
    ('ι', r'\ensuremath{\iota}'),
    ('κ', r'\ensuremath{\kappa}'),
    ('λ', r'\ensuremath{\lambda}'),
    ('μ', r'\ensuremath{\mu}'),
    ('ν', r'\ensuremath{\nu}'),
    ('ξ', r'\ensuremath{\xi}'),
    ('π', r'\ensuremath{\pi}'),
    ('ρ', r'\ensuremath{\rho}'),
    ('σ', r'\ensuremath{\sigma}'),
    ('τ', r'\ensuremath{\tau}'),
    ('υ', r'\ensuremath{\upsilon}'),
    ('φ', r'\ensuremath{\phi}'),
    ('χ', r'\ensuremath{\chi}'),
    ('ψ', r'\ensuremath{\psi}'),
    ('ω', r'\ensuremath{\omega}'),
    # Uppercase Greek — letters identical to Latin are mapped to plain ASCII;
    # the rest use \ensuremath to avoid the textgreek package requirement.
    ('Α', r'A'), ('Β', r'B'), ('Γ', r'\ensuremath{\Gamma}'),
    ('Δ', r'\ensuremath{\Delta}'),
    ('Ε', r'E'), ('Ζ', r'Z'), ('Η', r'H'), ('Θ', r'\ensuremath{\Theta}'),
    ('Ι', r'I'), ('Κ', r'K'), ('Λ', r'\ensuremath{\Lambda}'), ('Μ', r'M'),
    ('Ν', r'N'), ('Ξ', r'\ensuremath{\Xi}'), ('Ο', r'O'), ('Π', r'\ensuremath{\Pi}'),
    ('Ρ', r'P'), ('Σ', r'\ensuremath{\Sigma}'), ('Τ', r'T'), ('Υ', r'\ensuremath{\Upsilon}'),
    ('Φ', r'\ensuremath{\Phi}'), ('Χ', r'X'), ('Ψ', r'\ensuremath{\Psi}'), ('Ω', r'\ensuremath{\Omega}'),
    # Math / operators — \ensuremath avoids bare $ signs that confuse Pandoc
    # when the symbol is immediately followed by a digit (e.g. ≈5-10 µg/mL).
    ('−', r'\ensuremath{-}'),      # U+2212 MINUS SIGN (not ASCII hyphen)
    ('±', r'\ensuremath{\pm}'),
    ('×', r'\ensuremath{\times}'),
    ('÷', r'\ensuremath{\div}'),
    ('≈', r'\ensuremath{\approx}'),
    ('≤', r'\ensuremath{\leq}'),
    ('≥', r'\ensuremath{\geq}'),
    ('≠', r'\ensuremath{\neq}'),
    ('∞', r'\ensuremath{\infty}'),
    ('∑', r'\ensuremath{\sum}'),
    ('∫', r'\ensuremath{\int}'),
    ('√', r'\ensuremath{\surd}'),
    ('∂', r'\ensuremath{\partial}'),
    ('∈', r'\ensuremath{\in}'),
    ('∉', r'\ensuremath{\notin}'),
    ('∩', r'\ensuremath{\cap}'),
    ('∪', r'\ensuremath{\cup}'),
    ('⊂', r'\ensuremath{\subset}'),
    ('⊃', r'\ensuremath{\supset}'),
    ('→', r'\ensuremath{\rightarrow}'),
    ('←', r'\ensuremath{\leftarrow}'),
    ('↔', r'\ensuremath{\leftrightarrow}'),
    ('⇌', r'\ensuremath{\rightleftharpoons}'),
    ('↑', r'\ensuremath{\uparrow}'),
    ('↓', r'\ensuremath{\downarrow}'),
    # Misc
    ('°', r'\textdegree{}'),
    ('µ', r'\ensuremath{\mu}'),   # U+00B5 micro sign — map to math mu safely
    ('·', r'\ensuremath{\cdot}'),
    ('•', r'\textbullet{}'),       # \textbullet avoids a bare $ in text mode
    ('–', r'--'),
    ('—', r'---'),
    ('…', r'\ldots{}'),
    (''', "'"),
    (''', "'"),
    ('"', '``'),
    ('"', "''"),
    ('«', r'\guillemotleft{}'),
    ('»', r'\guillemotright{}'),
    ('©', r'\textcopyright{}'),
    ('®', r'\textregistered{}'),
    ('™', r'\texttrademark{}'),
    ('½', r'\ensuremath{\frac{1}{2}}'),
    ('¼', r'\ensuremath{\frac{1}{4}}'),
    ('¾', r'\ensuremath{\frac{3}{4}}'),
]


def unicode_to_latex(text: str) -> str:
    """Replace Unicode characters that pdflatex cannot handle with LaTeX equivalents.

    Safe to call on any string before it enters a .tex file.
    Does NOT escape standard LaTeX special characters — use escape_latex() for that.

    Args:
        text: String potentially containing raw Unicode characters.

    Returns:
        String with problematic Unicode replaced by equivalent LaTeX commands.
    """
    # m-07: Return empty string for None/falsy to match escape_latex behaviour
    # and prevent TypeError when result is used in string operations.
    if not text:
        return ''
    for char, replacement in _UNICODE_TO_LATEX:
        if char in text:
            text = text.replace(char, replacement)
    return text


def sanitize_latex_raw(text: str) -> str:
    """
    Sanitize user-provided raw LaTeX code.
    
    Removes potentially dangerous commands while allowing
    most LaTeX formatting commands.
    
    Args:
        text: Raw LaTeX from user
        
    Returns:
        Sanitized LaTeX
    """
    if not text:
        return ''
    
    text = str(text)
    
    # Remove potentially dangerous commands.
    # Macro-definition commands (\def, \let, \newcommand …) are included to
    # prevent attackers from aliasing a blocked command under a new name.
    dangerous_commands = [
        r'\\input',
        r'\\include',
        r'\\write',
        r'\\immediate',
        r'\\openout',
        r'\\openin',
        r'\\read',
        r'\\csname',
        r'\\expandafter',
        r'\\catcode',
        r'\\def',
        r'\\edef',
        r'\\gdef',
        r'\\xdef',
        r'\\let',
        r'\\newcommand',
        r'\\renewcommand',
    ]

    # Build a single combined pattern covering all dangerous commands.
    # Using a combined regex inside a stability loop prevents cross-command
    # bypass attacks such as \in\defput{} where removing \def reveals \input.
    # The inner per-command while loop only caught same-command nesting; this
    # outer stability loop catches cross-command reconstructions as well.
    _combined = re.compile(
        '(?:' + '|'.join(cmd + r'\b' for cmd in dangerous_commands) + ')',
        flags=re.IGNORECASE,
    )
    prev = None
    while prev != text:
        prev = text
        text = _combined.sub('', text)

    return text


# ── Markdown Sanitization ────────────────────────────────────────────────
def sanitize_markdown(text: str) -> str:
    """
    Light sanitization for EasyMDE Markdown input.

    Args:
        text: Markdown text from EasyMDE editor

    Returns:
        Stripped markdown string
    """
    return text.strip() if text else ''


# ── Filename Sanitization ─────────────────────────────────────────────────
def sanitize_filename(filename: str) -> str:
    """
    Sanitize a filename for safe storage.
    
    Args:
        filename: Original filename
        
    Returns:
        Safe filename (alphanumeric, hyphens, underscores, dots; no path traversal)
    """
    if not filename:
        return ''
    
    # Keep only safe characters
    filename = re.sub(r'[^\w\s\-\.]', '', filename)
    
    # Replace spaces with underscores
    filename = filename.replace(' ', '_')
    
    # m-06: Strip path traversal sequences.  After the regex above the only
    # dangerous remnant is '..' (dot-dot).  Replace all such sequences with
    # a single underscore so 'etc..passwd' becomes 'etc__passwd'.
    while '..' in filename:
        filename = filename.replace('..', '_')
    
    # Remove multiple dots (except the extension dot)
    parts = filename.rsplit('.', 1)
    if len(parts) == 2:
        name, ext = parts
        name = name.replace('.', '_')
        filename = f"{name}.{ext}"
    
    return filename.lower()
