import copy
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('main_preparer', Path(__file__).resolve().parents[1] / 'scripts/prepare_main_evaluation.py')
preparer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preparer)


def plan(tasks, name):
    return {'tasks': tasks, 'plan_id': name, 'settings': {'temperature': 1},
            'models': {'gemini': 'g'}, 'source_hash': 'source', 'providers': ['gemini']}


def task(qid, tid, condition='baseline'):
    return {'question_id': qid, 'task_id': tid, 'condition': condition,
            'provider': 'gemini', 'payload': {'text': tid}}


class MainPlanTest(unittest.TestCase):
    def test_shared_tasks_execute_once_and_keep_view_membership(self):
        a = task('q1', 'same')
        views = {'curated': plan([a], 'a'), 'automatic': plan([copy.deepcopy(a), task('q2', 'other')], 'b')}
        result = preparer.union_plan(views, ['q2', 'q1'])
        self.assertEqual([t['task_id'] for t in result['tasks']], ['other', 'same'])
        self.assertEqual(result['views']['curated']['task_ids'], ['same'])
        self.assertEqual(result['views']['automatic']['task_ids'], ['same', 'other'])

    def test_distinct_conditions_are_not_deduplicated_by_payload(self):
        a = task('q1', 'baseline')
        b = task('q1', 'filtered', 'filtered_rag'); b['payload'] = a['payload']
        result = preparer.union_plan({'automatic': plan([a], 'a'), 'filter-100': plan([b], 'b')}, ['q1'])
        self.assertEqual(len(result['tasks']), 2)

    def test_collision_or_inconsistent_settings_are_rejected(self):
        a = task('q1', 'same'); b = copy.deepcopy(a); b['payload'] = {'changed': True}
        with self.assertRaisesRegex(ValueError, 'collision'):
            preparer.union_plan({'a': plan([a], 'a'), 'b': plan([b], 'b')}, ['q1'])
        other = plan([a], 'b'); other['settings'] = {'temperature': 2}
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            preparer.union_plan({'a': plan([a], 'a'), 'b': other}, ['q1'])


if __name__ == '__main__':
    unittest.main()
