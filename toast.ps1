$ErrorActionPreference = 'Stop'
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime]
$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime]
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$body = [Security.SecurityElement]::Escape($env:GAMEBENCH_MESSAGE)
$link = [Security.SecurityElement]::Escape($env:GAMEBENCH_LINK)
$audio = if ($env:GAMEBENCH_SILENT -eq '1') { '<audio silent="true"/>' } else { '<audio src="ms-winsoundevent:Notification.Default"/>' }
$source = [Security.SecurityElement]::Escape($env:GAMEBENCH_SOURCE)
$xml.LoadXml("<toast activationType=`"protocol`" launch=`"$link`"><visual><binding template=`"ToastGeneric`"><text>$source · AI&#x5DE5;&#x4F5C;&#x53F0;</text><text>$body</text></binding></visual>$audio</toast>")
$sender = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Local.AIGameWorkbench')
$sender.Show([Windows.UI.Notifications.ToastNotification]::new($xml))
