"""Apply native Windows resource limits before processing untrusted files."""

import ctypes
from ctypes import wintypes


class BasicLimits(ctypes.Structure):
    _fields_ = [
        ('per_process_time', ctypes.c_int64),
        ('per_job_time', ctypes.c_int64),
        ('flags', wintypes.DWORD),
        ('min_working_set', ctypes.c_size_t),
        ('max_working_set', ctypes.c_size_t),
        ('active_processes', wintypes.DWORD),
        ('affinity', ctypes.c_size_t),
        ('priority', wintypes.DWORD),
        ('scheduling_class', wintypes.DWORD),
    ]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ('basic', BasicLimits),
        ('io_counters', ctypes.c_uint64 * 6),
        ('process_memory', ctypes.c_size_t),
        ('job_memory', ctypes.c_size_t),
        ('peak_process_memory', ctypes.c_size_t),
        ('peak_job_memory', ctypes.c_size_t),
    ]


def limit_current_process(memory_bytes, cpu_seconds):
    """Keep the job handle open for the remainder of this worker's lifetime."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
    ]
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel.GetCurrentProcess.argtypes = []
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL

    process_time = 0x0002
    active_process_limit = 0x0008
    process_memory = 0x0100
    extended_limit_information = 9
    limits = ExtendedLimits()
    limits.basic.flags = process_time | active_process_limit | process_memory
    limits.basic.per_process_time = cpu_seconds * 10_000_000
    limits.basic.active_processes = 1
    limits.process_memory = memory_bytes

    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.SetInformationJobObject(
        job, extended_limit_information, ctypes.byref(limits), ctypes.sizeof(limits),
    ) or not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
        error = ctypes.get_last_error()
        kernel.CloseHandle(job)
        raise ctypes.WinError(error)
    return job
