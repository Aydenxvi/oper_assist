"""Compare both implementations with an independent exponential oracle."""
import itertools
import random
import unittest

from oper.routing import LIBRARY, load_engine, plan, python_match


def oracle(requests, skills):
    """Rank all legal subsets by count, then inclusion in queue order."""
    def best(index, taken):
        if index == len(requests):
            return (0, ())
        count, flags = best(index + 1, taken)
        winner = (count, (False,) + flags)
        for slot, skill in enumerate(skills):
            if slot not in taken and skill & requests[index]:
                count, flags = best(index + 1, taken | {slot})
                winner = max(winner, (count + 1, (True,) + flags))
        return winner
    return best(0, set())


class MatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engines = [python_match]
        if LIBRARY.exists():
            cls.engines.append(load_engine("native"))

    def check_case(self, requests, skills):
        expected = oracle(requests, skills)
        reference = python_match(requests, skills)
        for engine in self.engines:
            result = engine(requests, skills)
            self.assertEqual(result, reference)
            self.assertEqual(len(result), len(requests))
            slots = [s for s in result if s != -1]
            self.assertEqual(len(slots), len(set(slots)))
            for request, slot in zip(requests, result):
                if slot != -1:
                    self.assertTrue(0 <= slot < len(skills) and request & skills[slot])
            self.assertEqual((len(slots), tuple(s != -1 for s in result)), expected)

    def test_exhaustive_two_languages(self):
        # 31 request lists x 40 slot lists = 1,240 small graphs.
        for n in range(5):
            for requests in itertools.product((1, 2), repeat=n):
                for size in range(4):
                    for skills in itertools.product((1, 2, 3), repeat=size):
                        self.check_case(requests, skills)

    def test_five_languages(self):
        rng = random.Random(1701)
        for _ in range(240):
            requests = [1 << rng.randrange(5) for _ in range(rng.randrange(7))]
            skills = [rng.randint(1, 31) for _ in range(rng.randrange(6))]
            self.check_case(requests, skills)

    def test_rematches_a_flexible_agent(self):
        for engine in self.engines:
            self.assertEqual(engine([1, 2], [3, 1]), [1, 0])
            self.assertEqual(engine([1, 2, 4], [5, 3, 2]), [1, 2, 0])

    def test_priority_is_preserved_when_capacity_runs_out(self):
        for engine in self.engines:
            self.assertEqual(engine([1, 2], [3]), [0, -1])

    def test_masks_and_capacity_bound(self):
        for engine in self.engines:
            for requests, skills in [([3], [3]), ([0], [1]), ([32], [1]),
                                     ([1], [0]), ([1], [32]), ([1], [1] * 129)]:
                with self.assertRaises(ValueError):
                    engine(requests, skills)
            self.assertEqual(engine([1] * 129, [1] * 128), list(range(128)) + [-1])

    def test_less_busy_agent_preferred(self):
        agents = [{"id": i, "online": True, "capacity": 3, "load": load, "languages": ["en"]}
                  for i, load in [(1, 2), (2, 0)]]
        tickets = [{"id": 123, "status": "waiting", "language": "en"}]
        self.assertEqual(plan(agents, tickets, python_match)[0]["agent"], 2)
