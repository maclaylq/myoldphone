using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading;
using System.Windows;
using System.Windows.Media;
using System.Windows.Threading;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;
using Drawing = System.Drawing;
using Forms = System.Windows.Forms;

internal sealed class WorkScreen : Window
{
    const string Widget = "https://desk.localhost/widget.html";
    static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    static readonly string Profile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "PhoneBoxDesk");
    readonly Forms.ContextMenuStrip menu = new Forms.ContextMenuStrip { ShowImageMargin = false, ShowCheckMargin = true };
    readonly Forms.NotifyIcon tray = new Forms.NotifyIcon();
    readonly Forms.ToolStripMenuItem status = new Forms.ToolStripMenuItem("正在启动工作屏…") { Enabled = false };
    readonly Forms.ToolStripMenuItem skins = new Forms.ToolStripMenuItem("切换形象") { Enabled = false };
    readonly Forms.ToolStripMenuItem visible = new Forms.ToolStripMenuItem("显示桌宠") { Checked = true };
    readonly Forms.ToolStripMenuItem motion = new Forms.ToolStripMenuItem("键鼠联动") { Checked = true };
    readonly Forms.ToolStripMenuItem pair = new Forms.ToolStripMenuItem("无线配对说明");
    readonly Forms.ToolStripMenuItem forget = new Forms.ToolStripMenuItem("解除安卓配对…") { Enabled = false };
    Connect prompt;
    readonly Forms.ToolStripMenuItem browser = new Forms.ToolStripMenuItem("打开本机工作屏") { Enabled = false };
    readonly Dictionary<string,Forms.ToolStripMenuItem> choices = new Dictionary<string,Forms.ToolStripMenuItem>();
    readonly WebView2CompositionControl view = new WebView2CompositionControl();
    readonly DispatcherTimer heartbeat = new DispatcherTimer { Interval = TimeSpan.FromSeconds(5) };
    readonly Process host = new Process();
    bool ready, closed, started;
    string address;

    [STAThread]
    static void Main()
    {
        using var single = new Mutex(true, @"Local\PhoneBoxDesk.App", out bool first);
        using var reopen = new EventWaitHandle(false, EventResetMode.AutoReset, @"Local\PhoneBoxDesk.Show");
        if (!first) { reopen.Set(); return; }
        Directory.CreateDirectory(Profile);
        var app = new Application();
        var main = new WorkScreen();
        var wake = ThreadPool.RegisterWaitForSingleObject(reopen, (_,__) =>
            app.Dispatcher.BeginInvoke(new Action(() => main.ShowPet(true))), null, -1, false);
        app.Run(main);
        wake.Unregister(null);
    }

    WorkScreen()
    {
        Title = "工作屏桌宠";
        WindowStyle = WindowStyle.None;
        ResizeMode = ResizeMode.NoResize;
        AllowsTransparency = true;
        Background = Brushes.Transparent;
        ShowInTaskbar = ShowActivated = false;
        Topmost = true;
        Width = 246;
        Height = 201;
        Place();
        view.DefaultBackgroundColor = Drawing.Color.Transparent;
        view.AllowExternalDrop = false;
        Content = view;
        tray.Icon = Drawing.Icon.ExtractAssociatedIcon(Path.Combine(Root,"WorkScreen.exe"));
        tray.Text = "工作屏 · 右键打开菜单";
        tray.ContextMenuStrip = menu;
        menu.Items.AddRange(new Forms.ToolStripItem[] { status, new Forms.ToolStripSeparator(), skins,
            visible, motion, new Forms.ToolStripSeparator(), pair, forget, browser, new Forms.ToolStripSeparator() });
        menu.Items.Add("退出工作屏", null, (_,__) => Close());
        visible.Click += (_,__) => ShowPet(!IsVisible);
        tray.DoubleClick += (_,__) => ShowPet(!IsVisible);
        motion.Click += (_,__) => { motion.Checked = !motion.Checked; Sync(); };
        browser.Click += (_,__) => Process.Start(new ProcessStartInfo("http://127.0.0.1:18766/") { UseShellExecute = true });
        pair.Click += (_,__) => {
            if (MessageBox.Show("安卓设备和电脑接入同一局域网，打开安卓端工作屏，选择这台电脑。核对两端配对码后，在电脑上确认即可。\n\n已配对设备会自动重连。需要给新设备安装工作屏吗？",
                "工作屏 · 无线配对",MessageBoxButton.YesNo,MessageBoxImage.Information)==MessageBoxResult.Yes)
                Process.Start("explorer.exe","/select,\""+Path.Combine(Root,"desk.apk")+"\"");
        };
        forget.Click += (_,__) => {
            if (MessageBox.Show("解除所有安卓设备与这台电脑的配对？再次连接需要重新确认。",
                "工作屏",MessageBoxButton.OKCancel,MessageBoxImage.Question,MessageBoxResult.Cancel)==MessageBoxResult.OK) {
                prompt?.Close();
                Send("forget");
                Send("status");
            }
        };
        tray.Visible = true;
        SystemParameters.StaticPropertyChanged += ChangeWorkArea;
        heartbeat.Tick += (_,__) => Send("status");
        Loaded += OnLoaded;
        Closed += OnClosed;
    }

    void Place()
    {
        Rect area = SystemParameters.WorkArea;
        Left = area.Right-Width-16;
        Top = area.Bottom-Height-12;
    }

    void ChangeWorkArea(object sender, System.ComponentModel.PropertyChangedEventArgs args)
    {
        if (args.PropertyName=="WorkArea") Dispatcher.BeginInvoke(new Action(Place));
    }

    void ShowPet(bool show)
    {
        if (show) { Place(); Show(); }
        else Hide();
        visible.Checked = show;
        Sync();
    }

    static void Log(string message)
    {
        try {
            string log = Path.Combine(Profile,"startup.log");
            if (File.Exists(log) && new FileInfo(log).Length>256*1024) File.WriteAllText(log,"");
            File.AppendAllText(log,DateTime.Now.ToString("s")+" "+message+Environment.NewLine,Encoding.UTF8);
        } catch (IOException) {}
    }

    async void OnLoaded(object sender, RoutedEventArgs args)
    {
        Loaded -= OnLoaded;
        Log("工作屏启动");
        try {
            host.StartInfo = new ProcessStartInfo(Path.Combine(Root,"service","DeskHost.exe")) {
                UseShellExecute=false, CreateNoWindow=true, RedirectStandardInput=true,
                RedirectStandardOutput=true, StandardOutputEncoding=Encoding.UTF8, WorkingDirectory=Root
            };
            host.OutputDataReceived += (_,e) => {
                if (e.Data!=null) Dispatcher.BeginInvoke(new Action(()=>Receive(e.Data)));
            };
            host.EnableRaisingEvents = true;
            host.Exited += (_,__) => Dispatcher.BeginInvoke(new Action(()=> {
                if (!closed) {
                    started = false;
                    heartbeat.Stop();
                    browser.Enabled = forget.Enabled = false;
                    status.Text = "服务未启动";
                    Warn("数据进程已退出，请检查 18765 端口是否被占用后重启工作屏。");
                }
            }));
            started = host.Start();
            host.BeginOutputReadLine();
            heartbeat.Start();
        } catch (Exception ex) {
            Log("服务启动失败 "+ex.GetType().Name);
            Warn("无法启动数据服务，请重新安装工作屏。");
        }

        try {
            var env = await CoreWebView2Environment.CreateAsync(null,Path.Combine(Profile,"WebView"));
            if (closed) return;
            await view.EnsureCoreWebView2Async(env);
            if (closed) return;
            var core = view.CoreWebView2;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreBrowserAcceleratorKeysEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsZoomControlEnabled = false;
            core.SetVirtualHostNameToFolderMapping("desk.localhost",Path.Combine(Root,"widget"),
                CoreWebView2HostResourceAccessKind.Deny);
            core.NavigationStarting += (_,e) => { e.Cancel = e.Uri!=Widget; };
            core.NewWindowRequested += (_,e) => { e.Handled=true; };
            core.WebMessageReceived += (_,e) => {
                if (e.Source==Widget) FromPet(e.TryGetWebMessageAsString());
            };
            core.NavigationCompleted += (_,e) => {
                if (!e.IsSuccess) Warn("桌宠页面加载失败，请重新启动工作屏。");
            };
            core.Navigate(Widget);
        } catch (Exception ex) {
            Log("桌宠启动失败 "+ex.GetType().Name+" "+ex.HResult);
            Warn("桌宠启动失败，请检查 Microsoft Edge WebView2 运行环境。");
        }
    }

    void Warn(string message)
    {
        Log(message);
        tray.ShowBalloonTip(5000,"工作屏",message,Forms.ToolTipIcon.Warning);
    }

    void FromPet(string message)
    {
        if (message=="menu") menu.Show(Forms.Cursor.Position);
        if (message.StartsWith("choices ")) {
            choices.Clear();
            skins.DropDownItems.Clear();
            foreach (var row in message.Substring(8).Split('|')) {
                var fields = row.Split('=');
                var id = fields[0];
                var option = new Forms.ToolStripMenuItem(fields[1]);
                option.Click += (_,__) => { ShowPet(true); Post("skin "+id); };
                choices[id]=option;
                skins.DropDownItems.Add(option);
            }
        } else if (message.StartsWith("skin ") && choices.TryGetValue(message.Substring(5),out var current)) {
            foreach (var item in choices.Values) item.Checked = item==current;
            ready = skins.Enabled = true;
            Log($"桌宠就绪 {current.Text}，{choices.Count} 种形象，位置 {Left:0},{Top:0}");
            Sync();
        }
    }

    void Post(string message)
    {
        if (ready && !closed) view.CoreWebView2.PostWebMessageAsString(message);
    }

    void Sync()
    {
        bool active = ready && IsVisible && motion.Checked;
        if (!active) Post("reset");
        Send(active?"show":"hide");
    }

    void Send(string command)
    {
        if (!started || host.HasExited) return;
        try { host.StandardInput.WriteLine(command); }
        catch (IOException) {}
    }

    void Receive(string line)
    {
        if (closed) return;
        if (line.StartsWith("pose ")) {
            if (motion.Checked && IsVisible) Post(line);
            return;
        }
        if (line.StartsWith("wifi_request ")) {
            var fields=line.Split(new[]{' '},5);
            if (fields.Length!=5 || fields[2].Length!=8) return;
            prompt?.Close();
            prompt=new Connect(fields,Send);
            prompt.Closed += (_,__) => prompt=null;
            prompt.Show();
            return;
        }
        if (line.StartsWith("route ")) {
            string state = line=="route wifi" ? "无线已连接" : "等待无线配对";
            tray.Text = status.Text = $"工作屏 · {state} · {address}";
            return;
        }
        Log(line);
        if (line.StartsWith("ready ")) {
            address=line.Substring(6);
            forget.Enabled = address!="等待局域网";
            tray.Text=status.Text="工作屏 · "+address;
            Send("status");
            Sync();
        } else if (line=="local_browser") {
            browser.Enabled=true;
        } else if (line.StartsWith("unavailable ")) {
            status.Text="无法启动无线服务，正在重试";
        } else if (line=="已确认安卓设备无线配对") {
            tray.ShowBalloonTip(2500,"工作屏","无线配对已完成",Forms.ToolTipIcon.Info);
        }
    }

    void OnClosed(object sender, EventArgs args)
    {
        closed=true;
        prompt?.Close();
        heartbeat.Stop();
        SystemParameters.StaticPropertyChanged -= ChangeWorkArea;
        tray.Visible=false;
        tray.Dispose();
        menu.Dispose();
        view.Dispose();
        Send("exit");
        if (started) host.WaitForExit(4000);
        host.Dispose();
    }
}
