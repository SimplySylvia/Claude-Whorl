"""Find functions that lead back to themselves through the calls they make."""


def circles(calls):
    """
    Find a way round in every group of functions that can all reach each other.

    Parameters
    ----------
    calls : dict of str to list of str
        The functions each function calls.

    Returns
    -------
    list of list of str
        For each group, a shortest way round from its first function, which isn't repeated at the end. Sorted.
    """
    return sorted(_way_round(calls, group) for group in groups(calls))


def groups(calls):
    """
    Find every group of functions that can all reach each other, or of anything else that leads to more of its kind.

    Parameters
    ----------
    calls : dict of str to list of str
        What each one leads to.

    Returns
    -------
    list of set of str
        The groups. One that only leads to itself is a group too.

    Notes
    -----
    This is Tarjan's method, written without recursion because a real repo is deeper than Python allows.
    """
    number, low, stack, held, found = {}, {}, [], set(), []
    for root in sorted(calls):
        waiting = [] if root in number else [(root, iter(sorted(set(calls[root]))))]
        while waiting:
            node, others = waiting[-1]
            if node not in number:
                number[node] = low[node] = len(number)
                stack.append(node)
                held.add(node)
            for other in others:
                if other not in number:
                    waiting.append((other, iter(sorted(set(calls.get(other, ()))))))
                    break
                if other in held:
                    low[node] = min(low[node], number[other])
            else:
                waiting.pop()
                if waiting:
                    low[waiting[-1][0]] = min(low[waiting[-1][0]], low[node])
                if low[node] == number[node]:
                    group = [stack.pop()]
                    while group[-1] != node:
                        group.append(stack.pop())
                    held.difference_update(group)
                    found.append(group)
    return [set(group) for group in found if len(group) > 1 or group[0] in calls.get(group[0], ())]


def _way_round(calls, group):
    """
    Find a shortest way from the first function of a group back to itself.

    Parameters
    ----------
    calls : dict of str to list of str
        The functions each function calls.
    group : set of str
        The group.

    Returns
    -------
    list of str
        The functions on the way, in order.
    """
    first = min(group)
    ways, seen = [[first]], set()
    for way in ways:  # grows while it is read, so shorter ways come first
        for other in sorted(set(calls.get(way[-1], ()))):
            if other == first:
                return way
            if other in group and other not in seen:
                seen.add(other)
                ways.append([*way, other])
    return [first]
