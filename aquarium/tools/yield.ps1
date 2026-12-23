# Give way to everything else on the machine: idle priority on the processor and on the graphics card (a build session
# must not disturb a live picture). yield.ps1 -id <process id>
param([int]$id)
Add-Type @"
using System; using System.Runtime.InteropServices;
public class K { [DllImport("gdi32.dll")] public static extern int D3DKMTSetProcessSchedulingPriorityClass(IntPtr p, int c);
 [DllImport("gdi32.dll")] public static extern int D3DKMTGetProcessSchedulingPriorityClass(IntPtr p, out int c); }
"@
$p = Get-Process -Id $id
$p.PriorityClass = 'Idle'
$r = [K]::D3DKMTSetProcessSchedulingPriorityClass($p.Handle, 0); $c = -1; [void][K]::D3DKMTGetProcessSchedulingPriorityClass($p.Handle, [ref]$c)
"$($p.ProcessName) $id cpu=$($p.PriorityClass) gpu=$c result=$r"
