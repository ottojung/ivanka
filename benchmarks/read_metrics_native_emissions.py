"""Explicitly loaded experimental Rust emission kernel; never auto-build."""
import ctypes
from pathlib import Path
import numpy as np


class Kernel:
    def __init__(self,path):
        path=Path(path).resolve(strict=True)
        if not path.is_file():
            raise ValueError("native emission library is not a file")
        self.library=ctypes.CDLL(str(path))
        self.call=self.library.ivanka_exact_emission_windows
        u8=np.ctypeslib.ndpointer(dtype=np.uint8,ndim=1,flags=("C_CONTIGUOUS","ALIGNED"))
        f64=np.ctypeslib.ndpointer(dtype=np.float64,ndim=2,flags=("C_CONTIGUOUS","ALIGNED"))
        output=np.ctypeslib.ndpointer(dtype=np.float64,ndim=1,flags=("C_CONTIGUOUS","ALIGNED","WRITEABLE"))
        self.call.argtypes=(u8,ctypes.c_size_t,f64,ctypes.c_size_t,output,ctypes.c_size_t)
        self.call.restype=ctypes.c_int

    def windows(self,encoded,table):
        if (not isinstance(encoded,np.ndarray) or encoded.ndim!=1
                or encoded.dtype!=np.uint8 or not isinstance(table,np.ndarray)
                or table.ndim!=2 or table.shape[1]!=5 or table.dtype!=np.float64):
            raise ValueError("invalid native emission input")
        n=len(encoded)-len(table)+1
        if n<=0:
            return np.empty(0,dtype=np.float64)
        if not len(table):
            return np.zeros(n,dtype=np.float64)
        out=np.empty(n,dtype=np.float64)
        rc=self.call(encoded,len(encoded),table,len(table),out,n)
        if rc:
            raise ValueError("native emission kernel rejected input")
        return out
