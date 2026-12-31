# Suspend, Resume or Stop one process and everything it started (win_job.sh). A child counts only if it is younger than its parent: Windows uses numbers again.
param([int]$Root, [ValidateSet('Suspend', 'Resume', 'Stop')][string]$Do)
Add-Type -Name N -Namespace W -MemberDefinition '[DllImport("ntdll.dll")] public static extern int NtSuspendProcess(System.IntPtr h); [DllImport("ntdll.dll")] public static extern int NtResumeProcess(System.IntPtr h);'
$all = Get-CimInstance Win32_Process
$set = @($all | ? { $_.ProcessId -eq $Root -and $_.Name -eq 'powershell.exe' })
for ($i = 0; $i -lt $set.Count; $i++) { $p = $set[$i]; $set += @($all | ? { $_.ParentProcessId -eq $p.ProcessId -and $_.CreationDate -ge $p.CreationDate -and $_.Name -notmatch 'zenserver|conhost' }) }
foreach ($p in $set) { try { $h = Get-Process -Id $p.ProcessId -ErrorAction Stop
    if ($Do -eq 'Suspend') { [void][W.N]::NtSuspendProcess($h.Handle) } else { [void][W.N]::NtResumeProcess($h.Handle) }
    if ($Do -eq 'Stop') { Stop-Process -Id $p.ProcessId -Force } } catch {} }
"${Do}: $($set.Count) processes"
