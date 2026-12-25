"""Work out which code each queue and each clock starts."""


class Jobs:
    """
    The jobs of a repo.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        What `jobs.look_at_jobs` noted in every file, by what it is.
    """

    def __init__(self, noted):
        self.jobs = noted.get("job", ())
        self.queues = {(clue.file, clue.data["variable"]): clue.data["on"] for clue in noted.get("queue", ()) if clue.data["variable"]}
        self.handed = {}
        for clue in noted.get("hand", ()):
            if clue.leads[0][0] == "function":
                self.handed.setdefault(clue.leads[0][1], []).append(clue)

    def all(self):
        """
        List the jobs.

        Yields
        ------
        clue : rules.clues.Kept
            Where it is set up. For a function that starts a worker with what it is handed, that is each place that calls it.
        job : dict
            The data of the ``job``.
        on : str
            The queue, the event or the schedule.
        leads : list of list
            Where the names of its code lead.
        makers : list of list
            Where that of the function leads that makes the code, if one does.
        """
        for clue in self.jobs:
            on, leads = clue.data.get("on"), clue.leads
            if clue.data.get("held"):
                _, _, file, name = leads[0]
                on, leads = self.queues.get((file, name)) or self.queues.get((clue.file, name)), leads[1:]
                if on is None:
                    continue  # postcss().process(css) has nothing to do with a queue
            calls = self.handed.get(clue.node, ()) if "code" in clue.data else ()
            for call in calls:
                says, has = call.data["says"], call.data["has"]
                if clue.data["code"] < len(has):
                    first = 1 + sum(has[: clue.data["code"]])
                    named = says[clue.data["said"]] if clue.data.get("said", len(says)) < len(says) else on
                    leads = call.leads[first : first + has[clue.data["code"]]]
                    yield call, clue.data, named, *_split(leads, call.data["made"][clue.data["code"]])
            if not calls:
                yield clue, clue.data, on, *_split(leads, clue.data.get("made", 0))


def _split(leads, made):
    """
    Take the function that makes the code from the rest.

    Parameters
    ----------
    leads : list of list
        Where the names lead.
    made : int
        How many of the last ones are such a function.

    Returns
    -------
    tuple of (list, list)
        The rest, and those.
    """
    return leads[: len(leads) - made], leads[len(leads) - made :]
