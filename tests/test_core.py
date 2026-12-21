"""Basic tests for the coop_trust core package."""

import unittest

import coop_trust as ct


def _links(group, strength=1.0):
    from itertools import combinations
    return {p: strength for p in combinations(sorted(group), 2)}


class TestDependency(unittest.TestCase):

    def test_links_learned_from_shared_errors(self):
        """Two sources wrong together on enough events -> a link."""
        votes = (1, 1, None, None)
        history = [(votes, 0)] * 6
        links = ct.association_links(history, 4)
        self.assertIn((0, 1), links)
        self.assertGreater(links[(0, 1)], 0)

    def test_no_link_below_min_joint(self):
        votes = (1, 1, None, None)
        history = [(votes, 0)] * 3          # below MIN_JOINT=4
        links = ct.association_links(history, 4)
        self.assertNotIn((0, 1), links)

    def test_no_link_when_errors_are_unrelated(self):
        history = [((1, 0, None, None), 0)] * 5   # only source 0 is wrong
        links = ct.association_links(history, 4)
        self.assertEqual(links, {})

    def test_groups_are_not_merged_transitively(self):
        """A–B and B–C linked, but A–C not -> A and C must stay apart."""
        links = {(0, 1): 1.0, (1, 2): 1.0}
        groups = ct.direct_groups([0, 1, 2], links)
        # No pair in the result may contain {0,2} together: merging through B
        # would treat A and C as dependent without direct evidence.
        for g in groups:
            self.assertFalse(0 in g and 2 in g,
                             'transitive merging must not happen')

    def test_full_clique_is_one_group(self):
        """When every pair is directly linked, the whole clique is one group."""
        links = _links({0, 1, 2})
        groups = ct.direct_groups([0, 1, 2], links)
        self.assertEqual([set(g) for g in groups], [{0, 1, 2}])


class TestDiscount(unittest.TestCase):

    def test_group_without_outside_support_is_discounted(self):
        votes = (1, 1, 1, 0, 0)
        groups = [{0, 1, 2}]
        mass, detail = ct.conditional_discount(votes, _links({0, 1, 2}),
                                               groups)
        self.assertAlmostEqual(mass, 1.0, places=6)

    def test_group_with_outside_support_is_not_discounted(self):
        votes = (1, 1, 1, 1, 0)          # source 3 supports outside the group
        groups = [{0, 1, 2}]
        mass, _ = ct.conditional_discount(votes, _links({0, 1, 2}), groups)
        self.assertAlmostEqual(mass, 4.0, places=6)

    def test_no_links_means_no_discount(self):
        votes = (1, 1, 1, 0, 0)
        mass, _ = ct.conditional_discount(votes, {}, [{0, 1, 2}])
        self.assertAlmostEqual(mass, 3.0, places=6)


class TestDecision(unittest.TestCase):

    def test_confirm_without_links(self):
        verdict, _ = ct.decide((1, 1, 1, 0, 0), {}, [], physical=ct.E_NONE)
        self.assertEqual(verdict, 1)

    def test_reject_with_colluding_group(self):
        verdict, info = ct.decide((1, 1, 1, 0, 0), _links({0, 1, 2}),
                                  [{0, 1, 2}], physical=ct.E_NONE)
        self.assertEqual(verdict, 0)
        self.assertAlmostEqual(info['support'], 1.0, places=6)

    def test_tie_abstains(self):
        verdict, _ = ct.decide((1, 1, 0, 0), {}, [], physical=ct.E_NONE)
        self.assertIsNone(verdict)

    def test_zero_opposition_low_mass_abstains(self):
        """One colluding witness against nobody is not enough to confirm."""
        verdict, info = ct.decide((1, 1, 1, None, None), _links({0, 1, 2}),
                                  [{0, 1, 2}], physical=ct.E_NONE)
        self.assertIsNone(verdict)
        self.assertAlmostEqual(info['support'], 1.0, places=6)

    def test_physical_positive_confirms(self):
        verdict, _ = ct.decide((1, 1, 1, 0, 0), {}, [], physical=ct.E_POSITIVE)
        self.assertEqual(verdict, 1)

    def test_physical_negative_rejects_all_in_group(self):
        verdict, _ = ct.decide((1, 1, 1, 0, 0), _links({0, 1, 2}), [{0, 1, 2}],
                               physical=ct.E_NEGATIVE)
        self.assertEqual(verdict, 0)

    def test_physical_negative_with_outside_supporter(self):
        """An outside supporter breaks the 'all in group' shortcut."""
        verdict, info = ct.decide((1, 1, 1, 1, 0), _links({0, 1, 2}),
                                  [{0, 1, 2}], physical=ct.E_NEGATIVE)
        self.assertEqual(verdict, 1)
        self.assertEqual(info['n_against'], 1)


class TestConfidence(unittest.TestCase):

    def test_quality_high_on_strong_links(self):
        history = [((1, 1, None), 0)] * 6
        links = _links({0, 1})
        q = ct.estimate_quality(history, links)
        self.assertEqual(q.grade, ct.GRADE_HIGH)

    def test_quality_low_on_weak_links(self):
        history = [((1, 1, None), 0)] * 6
        links = {(0, 1): 0.1}
        q = ct.estimate_quality(history, links)
        self.assertNotEqual(q.grade, ct.GRADE_HIGH)

    def test_low_grade_forces_abstention(self):
        verdict, grade, reason = ct.grade_verdict(1, ct.GRADE_LOW)
        self.assertIsNone(verdict)

    def test_medium_grade_downgrades_confirmation(self):
        verdict, grade, reason = ct.grade_verdict(1, ct.GRADE_MEDIUM)
        self.assertIsNone(verdict)

    def test_medium_grade_keeps_rejection(self):
        verdict, _, _ = ct.grade_verdict(0, ct.GRADE_MEDIUM)
        self.assertEqual(verdict, 0)


if __name__ == '__main__':
    unittest.main()
