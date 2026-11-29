import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'studio' / 'cloud-ai'))
from pose_lift import lift_points


def test_disconnected_surfaces():
    v=np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]])
    f=np.array([[0,1,2],[0,2,3],[4,5,6],[4,6,7]])
    row=lift_points(v,f,np.ones((100,100),bool),[[50,50,.9]])[0]
    assert row['status']=='ambiguous_depth' and row['position'] is None, row


if __name__=='__main__':
    test_disconnected_surfaces()
    print('Disconnected surfaces rejected')
