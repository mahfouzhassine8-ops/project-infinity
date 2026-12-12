"""Keep the remaining fixed 520 milestones in addition to the two original filters."""
import re
from filter_fold_trace import LINE, filtered_lines as original, STARTUP as retained

EXTRA = re.compile(
    r'InfinityStartupTrace stage=(?:request\.(?:begin|end)|builtin\.(?:resolve|resolved|result)|'
    r'lookup\.(?:wait|locked)|dispatch\.(?:wait|locked|fresh|reused)|'
    r'refused\.(?:empty_script|missing_script|null_invoker|shutdown|startup_gate|missing_handler|quarantine)|'
    r'gate\.(?:startup_closed|shutdown_closed)|execute\.(?:enter|missing_script)|'
    r'handler\.(?:begin|rejected|ready)|runtime\.(?:wait|locked|initialize|initialized|reused)|'
    r'gil\.(?:restore_wait|restore_acquired)|kodi\.(?:initialize|initialized)|observer\.(?:begin|returned))'
    r' request=\d+ invoker=-?\d+ tid=\d+ us=\d+ value=-?\d+ flags=\d+ tracked=\d+')


def milestone(body):
    return retained.fullmatch(body) or EXTRA.fullmatch(body)


def filtered_lines(lines):
    for line in lines:
        match = LINE.fullmatch(line.rstrip('\r\n'))
        if match and match[4] == 'Kodi':
            _, marker, suffix = match[5].partition('InfinityStartupTrace ')
            if marker and EXTRA.fullmatch(marker + suffix):
                yield ' '.join((*match.groups()[:4], marker + suffix))
                continue
        yield from original((line,))
