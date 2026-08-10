# R-280 S19 Windows RSS ABI remediation

Date: 2026-08-03

Status: **IMPLEMENTED; POST-CODE EXECUTION AUDIT PENDING**

## Problem and evidence

The first R-279 command failed before audio because the current Python wrapper
required the new TSE1 exports from the immutable S12 Core. R-279 remediation
made TSE1 an all-or-none optional capability: the S12 Core exposes 0/4 exports,
the S19 Core exposes 4/4, a partial ABI is rejected, and both Cores decode the
same retained S12 stream to identical PCM.

The sealed remediation command then reached long-1 but returned
`PROFILE_NEGATIVE` because the Windows RSS query was unavailable. The exact
receipt is
`G:/Resonith/artifacts/r279-s19-complete-20260803-b/final-receipt.json`, SHA-256
`fe0a49c858bee3c6c7bdb76f7ad6bd087618370cece93a76318101006d5ef99f`.
It retained and independently decoded the exact 975,280-byte S12 fallback.
This is an instrumentation verdict, not a codec byte/quality verdict.

A controlled same-process probe isolated the cause. Untyped `ctypes` calls
treated the 64-bit pseudo-HANDLE as the default C `int` and returned zero.
Declaring `GetCurrentProcess` as `VOID -> HANDLE` and
`GetProcessMemoryInfo` as `HANDLE, pointer, DWORD -> BOOL` returned a positive
peak RSS through both Psapi and K32 entry points. The independent auditor
confirmed the declarations against the local Windows SDK.

## Alternatives and decision

- Discard S19: rejected because no algorithm verdict was produced.
- Ignore RSS or raise its limit: rejected because the measurement was absent,
  not above the limit.
- Use a new dependency or external sampler: rejected for this bounded
  same-process gate.
- Declare the WinAPI ABI exactly and remain fail-closed on a zero return:
  selected as the smallest coherent correction.

The implementation uses `WinDLL(..., use_last_error=True)`, explicit argument
and result types, and reports the Windows error code only on failure. It does
not accept a nominally successful call unless peak RSS is strictly positive.
It does not change syntax, proposals, RDO, thresholds, audio, or resource ceilings.
Focused evidence is 9/9 Python tests plus the unchanged 1,027-vector,
103-mutation, four-partition and eight-seek synthetic PASS. The test-file
allowance increases only to hold the required success and typed-failure
witnesses; the complete package remains 3,013/3,920 lines.

## Gate

No new real-audio execution is authorized until the independent auditor
validates the exact manifest. If authorized, exactly one fresh-root `complete`
command may run at `r279-s19-complete-20260803-c`. Any unavailable or excessive
RSS remains a typed `PROFILE_NEGATIVE`; any byte, quality, identity, or resource
failure retains exact S12 fallback. Root-b evidence remains immutable.
