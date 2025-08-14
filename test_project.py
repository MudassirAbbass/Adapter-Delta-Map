import unittest, tempfile, json
from pathlib import Path
import main as m


class Tests(unittest.TestCase):
    def test_learning(self):
        model = m.Mini(json.loads(Path('prompts.json').read_text()))
        self.assertLess(model.loss[-1], model.loss[0])
        self.assertEqual(model.predict('route urgent ticket', True)[2], 'priority')
        self.assertEqual(model.predict('route urgent ticket', False)[2], 'normal')

    def test_causality(self):
        model = m.Mini(json.loads(Path('prompts.json').read_text()))
        a, b = [model.predict(s, True)[0] for s in ('route urgent case', 'route urgent ticket')]
        m.np.testing.assert_allclose(a[:, :2], b[:, :2])

    def test_identical(self):
        a = m.np.zeros((2, 3, 4))
        for score in m.distances(a, a):
            self.assertFalse(score.any())


    def test_round_trip(self):
        data=json.loads(Path('prompts.json').read_text())
        model=m.Mini(data,rank=5,steps=8)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'model.npz'
            model.save(path)
            again=m.Mini.load(path)
            for mode in (False,True):
                m.np.testing.assert_allclose(model.predict('urgent case',mode)[1],again.predict('urgent case',mode)[1])
