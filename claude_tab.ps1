param([Parameter(Mandatory)][guid]$SessionId)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class BenchTab { [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int cmd); }'
$ui=[System.Windows.Automation.AutomationElement]
$scope=[System.Windows.Automation.TreeScope]
$tab=New-Object System.Windows.Automation.PropertyCondition($ui::ControlTypeProperty,[System.Windows.Automation.ControlType]::TabItem)
$term=New-Object System.Windows.Automation.PropertyCondition($ui::ClassNameProperty,'CASCADIA_HOSTING_WINDOW_CLASS')
$marker="[GB:$SessionId]"
$hits=@()
foreach ($window in $ui::RootElement.FindAll($scope::Children,$term)) {
    foreach ($item in $window.FindAll($scope::Descendants,$tab)) {
        if ($item.Current.Name.Contains($marker)) { $hits+=@{tab=$item; hwnd=$window.Current.NativeWindowHandle} }
    }
}
if ($hits.Count -ne 1) { exit 3 }
$hit=$hits[0]
if ([BenchTab]::IsIconic($hit.hwnd)) { [void][BenchTab]::ShowWindow($hit.hwnd,9) }
$selection=$hit.tab.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern)
$selection.Select()
[void][BenchTab]::SetForegroundWindow($hit.hwnd)
if (-not $selection.Current.IsSelected) { exit 4 }
Write-Output $hit.hwnd
