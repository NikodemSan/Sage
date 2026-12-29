"""Keep a test worker and any children on one specified physical lane."""
import ctypes
import os


def pin(cpu,background=True):
    assert cpu in (0,2,4,6,8,10)
    for name in ('OPENBLAS_NUM_THREADS','NUMBA_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ[name]='1'
    assert not any(k.startswith('SAGE_') for k in os.environ)
    assert os.name=='nt'
    k = ctypes.WinDLL('kernel32',use_last_error=True)
    h = ctypes.c_void_p(-1)
    assert k.SetPriorityClass(h,0x40 if background else 0x4000)
    assert k.SetProcessAffinityMask(h,ctypes.c_size_t(1<<cpu))
    mask=ctypes.c_size_t()
    system=ctypes.c_size_t()
    assert k.GetProcessAffinityMask(h,ctypes.byref(mask),ctypes.byref(system))
    assert mask.value==1<<cpu
    return dict(cpu=cpu,priority=k.GetPriorityClass(h))
