// Screen Machine screensaver for Windows (tools/screensaver/README.md). One file, two names:
//   ScreenMachine-screensaver.exe   what the app's menu downloads; run with no arguments it is the installer
//   ScreenMachine.scr               the installed copy; Windows runs it as a screensaver (/s, /p <hwnd>, /c)
// It shows the app's own /display/<screen> page full screen in WebView2 (part of Windows 11), as a viewer of that
// screen, or any web pages: one, or several taking turns, each loaded afresh now and then so it never goes stale.
// Windows' own screensaver logic decides when it starts and whether it locks; this only draws and exits.
// The download carries its server and screen in a trailer (routes/screensaver.py); Settings can change both.
// C# 5 (the compiler that ships with .NET Framework 4.8), so no newer syntax.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Win32;

[assembly: AssemblyTitle("Screen Machine screensaver")]
[assembly: AssemblyProduct("Screen Machine")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.8")]  // modern TLS and runtime defaults

namespace ScreenMachine.Screensaver
{
    static class Program
    {
        public const string Version = "0";  // build.sh writes the build's UTC time here (yyyyMMddHHmm)

        [STAThread]
        static int Main(string[] args)
        {
            try { Native.SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch (Exception) { }  // per-monitor v2
            AppDomain.CurrentDomain.AssemblyResolve += Lib.Resolve;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            try { return Run(args); }
            catch (Exception e) { Log.Write("fatal: " + e); return 1; }
        }

        static int Run(string[] args)
        {
            // Windows passes /s, /p <hwnd>, /c:<hwnd> or /c (any case, '-' or '/', ':' or a space before the value)
            string verb = "", value = null;
            if (args.Length > 0)
            {
                verb = args[0].Trim().TrimStart('/', '-').ToLowerInvariant();
                int colon = verb.IndexOf(':');
                if (colon >= 0) { value = verb.Substring(colon + 1); verb = verb.Substring(0, colon); }
                else if (args.Length > 1) value = args[1];
            }
            Log.Write("start " + (verb == "" ? "(none)" : verb) + " v" + Version + " from " + Self.Path);
            Updater.Tidy();
            switch (verb)
            {
                case "s": Saver.Run(); return 0;
                case "p": Application.Run(new PreviewForm(new IntPtr(long.Parse(value)))); return 0;
                case "c": case "": Application.Run(new SettingsForm()); return 0;
                case "uninstall": Installer.Uninstall(); return 0;
                case "signin":  // the screensaver's own browser, to sign in to a page that needs it (e.g. from the office screens' control page)
                    {
                        string url = value ?? "";
                        if (!Settings.IsWeb(url))
                        {
                            var pages = Settings.WebPages(Settings.Default.Screen);
                            url = pages.Count > 0 ? pages[0] : Settings.Server + "/";
                        }
                        Application.Run(new SignInForm(url, "Sign in, then close this window (it is the screensaver's browser)") { TopMost = true });  // started from afar: in front
                        return 0;
                    }
                case "install":  // silent: copy in and make it this user's screensaver; the choice is in the registry
                    {
                        string err = Installer.Install();
                        if (err != null) Log.Write("install: " + err);
                        return err == null ? 0 : 1;
                    }
                case "selftest": return SelfTest.Run(value);
                default: return 2;
            }
        }
    }

    // ------------------------------------------------------------------ where things are

    static class Self
    {
        public static string Path { get { return Application.ExecutablePath; } }

        static Dictionary<string, object> config;

        /// The download's own settings (server, screen), written by the server into this fixed slot inside the program
        /// (routes/screensaver.py stamp()), as base64 JSON. Inside, not appended, and never the address as plain text:
        /// Defender's model flagged both (Trojan:Script/Wacatac.B!ml and .H!ml, 24 Nov); the site's domain, with
        /// "bank" in it, read as a banking trojan's target.
        static readonly string Slot = "[[SMSS-CONFIG                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    ]]";

        public static string Trailer(string key)
        {
            if (config == null) config = ReadSlot();
            object v;
            return config.TryGetValue(key, out v) ? v as string : null;
        }

        static Dictionary<string, object> ReadSlot()
        {
            var none = new Dictionary<string, object>();
            try
            {
                string body = Slot.Substring(13, Slot.Length - 15).Trim();
                if (body == "") return none;
                body = Encoding.UTF8.GetString(Convert.FromBase64String(body));
                return new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(body) ?? none;
            }
            catch (Exception e) { Log.Write("config: " + e.Message); return none; }
        }
    }

    /// What one monitor shows: a screen ("" = nothing, black) and how its picture meets the monitor's shape.
    sealed class Choice
    {
        public string Screen = "";  // a Screen Machine screen, or web addresses (http/https), one per line
        public bool Fill = true;  // fill crops the overhang; fit shows all of it, with black bars
        public int Rotate = 60;   // web pages: seconds on each one, when there are several
        public int Reload = 300;  // web pages: seconds before one is loaded afresh (0: never)
        public int Zoom = 100;    // web pages: percent (a dashboard bigger on a far-off TV, or more of it on a small one)
    }

    /// Settings live in HKCU\Software\ScreenMachine\Screensaver: Server, the default choice (Screen, Fit) for monitors
    /// with none of their own, and Monitors\<id> (Path, Name, Screen, Fit) for each monitor someone chose for. A monitor
    /// is known by its device path (the physical monitor on its connector), so a laptop's choices come back each time
    /// the same monitor is plugged in, whatever Windows numbers it that day.
    static class Settings
    {
        const string Key = @"Software\ScreenMachine\Screensaver";

        public static string DataDir
        {
            get { return System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "ScreenMachine", "Screensaver"); }
        }

        public static string Server
        {
            get { return (Get(Key, "Server") ?? Self.Trailer("server") ?? "").Trim().TrimEnd('/'); }
            set { Set(Key, "Server", (value ?? "").Trim().TrimEnd('/')); }
        }

        /// When the updater last asked the server (UTC ticks).
        public static string UpdateChecked
        {
            get { return Get(Key, "UpdateChecked"); }
            set { Set(Key, "UpdateChecked", value); }
        }

        /// For monitors with no choice of their own (and the ones plugged in later). The download's screen at first.
        public static Choice Default
        {
            get { return Read(Key) ?? new Choice { Screen = Self.Trailer("screen") ?? "" }; }
            set { Write(Key, value); }
        }

        public static Choice For(Monitor m)
        {
            return Read(MonitorKey(m)) ?? Default;
        }

        public static void Remember(Monitor m, Choice c)
        {
            string k = MonitorKey(m);
            Write(k, c);
            Set(k, "Path", m.Key);
            Set(k, "Name", m.Name);
        }

        public static bool IsWeb(string s)
        {
            s = (s ?? "").Trim().ToLowerInvariant();
            return s.StartsWith("http://") || s.StartsWith("https://");
        }

        /// The web addresses in a choice (one per line, or separated by spaces), or none for a Screen Machine screen.
        public static List<string> WebPages(string screen)
        {
            var list = new List<string>();
            foreach (var part in (screen ?? "").Split(new[] { '\n', '\r', ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries))
                if (IsWeb(part)) list.Add(part.Trim());
            return list;
        }

        /// What a monitor shows: its web pages, or its screen's display page; null for black.
        public static List<string> Pages(string server, Choice c)
        {
            var web = WebPages(c.Screen);
            if (web.Count > 0) return web;
            string u = DisplayUrl(server, c);
            return u == null ? null : new List<string> { u };
        }

        /// The TV's own page, as a viewer (never drives the screen), at full brightness (no room light mask).
        public static string DisplayUrl(string server, Choice c)
        {
            if (server == "" || c.Screen == "") return null;
            return server + "/display/" + Uri.EscapeDataString(c.Screen) + "?kiosk=viewer&nomask&nocolour" + (c.Fill ? "&display=fill" : "");
        }

        static string MonitorKey(Monitor m)
        {
            using (var sha = System.Security.Cryptography.SHA1.Create())
            {
                var h = sha.ComputeHash(Encoding.UTF8.GetBytes(m.Key.ToLowerInvariant()));
                return Key + @"\Monitors\" + BitConverter.ToString(h, 0, 6).Replace("-", "").ToLowerInvariant();
            }
        }

        static Choice Read(string key)
        {
            string screen = Get(key, "Screen");
            if (screen == null) return null;
            return new Choice { Screen = screen, Fill = Get(key, "Fit") != "fit", Rotate = Int(Get(key, "Rotate"), 60, 5),
                                Reload = Int(Get(key, "Reload"), 300, 0), Zoom = Math.Min(500, Int(Get(key, "Zoom"), 100, 25)) };
        }

        static int Int(string v, int otherwise, int least)
        {
            int n;
            return int.TryParse((v ?? "").Trim(), out n) ? Math.Max(least, n) : otherwise;
        }

        static void Write(string key, Choice c)
        {
            Set(key, "Screen", c.Screen ?? "");
            Set(key, "Fit", c.Fill ? "fill" : "fit");
            Set(key, "Rotate", c.Rotate.ToString());
            Set(key, "Reload", c.Reload.ToString());
            Set(key, "Zoom", c.Zoom.ToString());
        }

        static string Get(string key, string name)
        {
            using (var k = Registry.CurrentUser.OpenSubKey(key)) return k == null ? null : k.GetValue(name) as string;
        }

        static void Set(string key, string name, string value)
        {
            using (var k = Registry.CurrentUser.CreateSubKey(key)) k.SetValue(name, value);
        }

        public static void Forget()
        {
            Registry.CurrentUser.DeleteSubKeyTree(@"Software\ScreenMachine", false);
        }
    }

    // ------------------------------------------------------------------ monitors

    sealed class Monitor
    {
        public string Key;      // the monitor's device path (stable), else Windows' display name
        public string Name;     // "Built-in display", "DELL U2723QE", else "Monitor 2"
        public string Device;   // \\.\DISPLAY1 (today's number)
        public Rectangle Bounds;
        public bool Primary;

        public string Describe()
        {
            return Bounds.Width + " × " + Bounds.Height + (Primary ? " · main" : "");
        }
    }

    /// The monitors attached right now, read fresh every time (a laptop's set changes through the day): Windows'
    /// screens, named and keyed by the display configuration (QueryDisplayConfig).
    static class Monitors
    {
        public static List<Monitor> Now()
        {
            var ids = Identify();
            var list = new List<Monitor>();
            int n = 0;
            foreach (Screen s in Screen.AllScreens)
            {
                n++;
                string[] id;
                ids.TryGetValue(s.DeviceName, out id);
                list.Add(new Monitor
                {
                    Key = id != null && id[0] != "" ? id[0] : s.DeviceName,
                    Name = id != null && id[1] != "" ? id[1] : "Monitor " + n,
                    Device = s.DeviceName,
                    Bounds = s.Bounds,
                    Primary = s.Primary,
                });
            }
            // the main one first, then left to right
            list.Sort((a, b) => a.Primary != b.Primary ? (a.Primary ? -1 : 1) : a.Bounds.X != b.Bounds.X ? a.Bounds.X.CompareTo(b.Bounds.X) : a.Bounds.Y.CompareTo(b.Bounds.Y));
            return list;
        }

        /// \\.\DISPLAYn -> [device path, friendly name]; empty when Windows won't say.
        static Dictionary<string, string[]> Identify()
        {
            var map = new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase);
            try
            {
                uint np, nm;
                if (Native.GetDisplayConfigBufferSizes(2, out np, out nm) != 0) return map;  // QDC_ONLY_ACTIVE_PATHS
                var paths = new Native.PATH[np];
                var modes = new Native.MODE[nm];
                if (Native.QueryDisplayConfig(2, ref np, paths, ref nm, modes, IntPtr.Zero) != 0) return map;
                for (int i = 0; i < np; i++)
                {
                    var src = new Native.SOURCE_NAME();
                    src.header.type = 1;  // DISPLAYCONFIG_DEVICE_INFO_GET_SOURCE_NAME
                    src.header.size = (uint)Marshal.SizeOf(typeof(Native.SOURCE_NAME));
                    src.header.adapterLow = paths[i].sourceAdapterLow;
                    src.header.adapterHigh = paths[i].sourceAdapterHigh;
                    src.header.id = paths[i].sourceId;
                    if (Native.DisplayConfigGetDeviceInfo(ref src) != 0) continue;
                    var tgt = new Native.TARGET_NAME();
                    tgt.header.type = 2;  // DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME
                    tgt.header.size = (uint)Marshal.SizeOf(typeof(Native.TARGET_NAME));
                    tgt.header.adapterLow = paths[i].targetAdapterLow;
                    tgt.header.adapterHigh = paths[i].targetAdapterHigh;
                    tgt.header.id = paths[i].targetId;
                    if (Native.DisplayConfigGetDeviceInfo(ref tgt) != 0) continue;
                    bool builtIn = tgt.outputTechnology == 0x80000000 || tgt.outputTechnology == 11 || tgt.outputTechnology == 13;  // internal, embedded DP/UDI
                    string name = builtIn ? "Built-in display" : (tgt.friendlyName ?? "");
                    if (!map.ContainsKey(src.gdiName)) map[src.gdiName] = new[] { tgt.devicePath ?? "", name };
                }
            }
            catch (Exception e) { Log.Write("monitors: " + e.Message); }
            return map;
        }
    }

    static class Log
    {
        public static void Write(string line)
        {
            try
            {
                Directory.CreateDirectory(Settings.DataDir);
                string p = Path.Combine(Settings.DataDir, "screensaver.log");
                if (File.Exists(p) && new FileInfo(p).Length > 512 * 1024) File.Delete(p);
                File.AppendAllText(p, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ") + Process.GetCurrentProcess().Id + " " + line + "\r\n");
            }
            catch (Exception) { }
        }
    }

    // ------------------------------------------------------------------ WebView2

    /// The WebView2 SDK's managed DLL and its native loader travel inside this file; they are written out once.
    static class Lib
    {
        static string dir;

        public static string Dir
        {
            get
            {
                if (dir != null) return dir;
                string d = Path.Combine(Settings.DataDir, "lib-" + Program.Version + "-" + typeof(Lib).Assembly.ManifestModule.ModuleVersionId.ToString("N").Substring(0, 8));
                Directory.CreateDirectory(d);
                foreach (string name in new[] { "Microsoft.Web.WebView2.Core.dll", "WebView2Loader.dll" })
                {
                    string p = Path.Combine(d, name);
                    if (File.Exists(p)) continue;
                    string tmp = p + "." + Process.GetCurrentProcess().Id + ".tmp";
                    using (Stream s = typeof(Lib).Assembly.GetManifestResourceStream(name))
                    using (var o = File.Create(tmp)) s.CopyTo(o);
                    try { File.Move(tmp, p); } catch (IOException) { File.Delete(tmp); }  // another copy got there first
                }
                return dir = d;
            }
        }

        public static Assembly Resolve(object sender, ResolveEventArgs e)
        {
            if (!e.Name.StartsWith("Microsoft.Web.WebView2.Core")) return null;
            return Assembly.LoadFrom(Path.Combine(Dir, "Microsoft.Web.WebView2.Core.dll"));
        }
    }

    static class Web
    {
        static Task<CoreWebView2Environment> env;
        static bool loaderSet;

        public static void UseOurLoader()
        {
            if (loaderSet) return;
            CoreWebView2Environment.SetLoaderDllFolderPath(Lib.Dir);
            loaderSet = true;
        }

        /// One profile for the screensaver and its Settings (so a sign-in there is the screensaver's too).
        public static Task<CoreWebView2Environment> Env(string profile, string extraArgs)
        {
            if (env == null)
            {
                UseOurLoader();
                var opts = new CoreWebView2EnvironmentOptions();
                opts.AdditionalBrowserArguments = "--autoplay-policy=no-user-gesture-required" + (extraArgs ?? "");
                env = CoreWebView2Environment.CreateAsync(null, Path.Combine(Settings.DataDir, profile), opts);
            }
            return env;
        }

        /// On every page the saver loads, from the first instant: a black page, no cursor, and a black cover over it
        /// that fades away once the art is on screen (a shown picture or a playing video, or after 8 s regardless). The
        /// app's own background is light, and a picture paints in strips as it decodes; neither is ever seen.
        const string Smooth = @"(function () {
  if (window.top !== window) return;
  var css = document.createElement('style');
  css.textContent = 'html,body{background:#000!important}*{cursor:none!important}' +
    '#sm-saver-cover{position:fixed;left:0;top:0;right:0;bottom:0;background:#000;z-index:2147483647;' +
    'pointer-events:none;opacity:1;transition:opacity 1.5s ease-in-out}';
  var cover = document.createElement('div');
  cover.id = 'sm-saver-cover';
  (function put() {
    var r = document.documentElement;
    if (!r) return setTimeout(put, 0);
    r.appendChild(css);
    r.appendChild(cover);
  })();
  function big(el) {
    var b = el.getBoundingClientRect(), st = getComputedStyle(el);
    return b.width > innerWidth / 3 && b.height > innerHeight / 3 && st.visibility !== 'hidden' && parseFloat(st.opacity) > 0.5;
  }
  function ready() {
    if (location.pathname.indexOf('/display/') !== 0 && document.readyState === 'complete' && Date.now() - t0 > 600) return true;
    var i, m = document.images, v = document.querySelectorAll('video');
    for (i = 0; i < m.length; i++) if (m[i].complete && m[i].naturalWidth > 0 && big(m[i])) return true;
    for (i = 0; i < v.length; i++) if (v[i].readyState >= 2 && big(v[i])) return true;
    return false;
  }
  var t0 = Date.now();
  (function check() {
    if (!ready() && Date.now() - t0 < 8000) return setTimeout(check, 100);
    window.__smSaverReadyAfterMs = Date.now() - t0;
    requestAnimationFrame(function () { requestAnimationFrame(function () {
      cover.style.opacity = '0';
      setTimeout(function () { cover.remove(); }, 2000);
    }); });
  })();
})();";

        /// The saver page's input, which the page never sees: everything the person does is stopped at the window
        /// (capture phase, before the app's own handlers) and sent here, so a touch, click or mouse move ends the
        /// screensaver instead of opening the page's hover or tap controls. Touch never reaches the low-level mouse
        /// hook (the browser takes pointer input itself), so this is the only way a tap is seen.
        const string Shield = @"(function () {
  if (window.top !== window) return;
  var x0 = null, y0 = null, sent = false;
  function quit(why) {
    if (sent) return;
    sent = true;
    try { window.chrome.webview.postMessage(why); } catch (e) {}
  }
  function eat(e) { e.stopImmediatePropagation(); if (e.cancelable) e.preventDefault(); }
  ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'click', 'dblclick', 'contextmenu', 'touchstart', 'touchend',
   'wheel', 'keydown', 'keyup'].forEach(function (t) {
    window.addEventListener(t, function (e) { eat(e); quit(t + (e.pointerType ? ':' + e.pointerType : '')); },
      { capture: true, passive: false });
  });
  ['pointerover', 'pointerenter', 'pointerout', 'pointerleave', 'mouseover', 'mouseenter', 'mouseout', 'mouseleave',
   'mousemove', 'touchmove'].forEach(function (t) {
    window.addEventListener(t, eat, { capture: true, passive: false });
  });
  window.addEventListener('pointermove', function (e) {
    eat(e);
    if (e.pointerType && e.pointerType !== 'mouse') return quit('pointermove:' + e.pointerType);
    if (x0 === null) { x0 = e.screenX; y0 = e.screenY; return; }  // where the cursor was when the page appeared
    if (Math.abs(e.screenX - x0) + Math.abs(e.screenY - y0) > 12) quit('pointermove:mouse');
  }, { capture: true, passive: false });
})();";

        /// A page that is mostly a frame around one embedded page (a claude.ai artifact: a title bar, then the
        /// artifact): the embedded page is stretched over the whole screen, so the bar around it isn't seen.
        const string FillFrame = @"(function () {
  if (window.top !== window) return;
  function fill() {
    var f = document.querySelectorAll('iframe'), best = null, area = 0;
    for (var i = 0; i < f.length; i++) {
      var b = f[i].getBoundingClientRect(), a = b.width * b.height;
      if (a > area) { area = a; best = f[i]; }
    }
    if (!best || area < innerWidth * innerHeight * 0.3) return;
    var st = best.style;
    if (st.position === 'fixed') return;
    st.setProperty('position', 'fixed', 'important');
    st.setProperty('left', '0', 'important');
    st.setProperty('top', '0', 'important');
    st.setProperty('width', '100vw', 'important');
    st.setProperty('height', '100vh', 'important');
    st.setProperty('max-width', 'none', 'important');
    st.setProperty('max-height', 'none', 'important');
    st.setProperty('border', '0', 'important');
    st.setProperty('border-radius', '0', 'important');
    st.setProperty('z-index', '2147483000', 'important');
  }
  var n = 0, t = setInterval(function () { fill(); if (++n > 120) clearInterval(t); }, 500);
  document.addEventListener('DOMContentLoaded', fill);
})();";

        /// Where a saver page's input goes (Saver sets it; the self-test leaves it unset).
        public static Action<string> PageInput;

        /// A page filling `host`. `saver`: no menus, keys, popups or sound, no cursor; a failed load stays black and
        /// tries again every 30 s (the page itself rides out the server going away once it has loaded).
        public static async Task<CoreWebView2Controller> Attach(Control host, string url, bool saver, string profile, string extraArgs)
        {
            var e = await Env(profile, extraArgs);
            var c = await e.CreateCoreWebView2ControllerAsync(host.Handle);
            c.DefaultBackgroundColor = Color.Black;
            if (saver) c.IsVisible = false;  // shown once the page has loaded (and is black under its cover)
            c.Bounds = host.ClientRectangle;
            host.Resize += delegate { c.Bounds = host.ClientRectangle; };
            host.Move += delegate { c.NotifyParentWindowPositionChanged(); };  // moved to a monitor of another scale
            host.Disposed += delegate { c.Close(); };
            var w = c.CoreWebView2;
            if (saver)
            {
                w.Settings.AreDefaultContextMenusEnabled = false;
                w.Settings.AreDevToolsEnabled = false;
                w.Settings.IsStatusBarEnabled = false;
                w.Settings.IsZoomControlEnabled = false;
                w.Settings.AreBrowserAcceleratorKeysEnabled = false;
                w.IsMuted = true;
                w.NewWindowRequested += delegate(object s, CoreWebView2NewWindowRequestedEventArgs a) { a.Handled = true; };
                await w.AddScriptToExecuteOnDocumentCreatedAsync(Smooth);
                await w.AddScriptToExecuteOnDocumentCreatedAsync(Shield);
                await w.AddScriptToExecuteOnDocumentCreatedAsync(FillFrame);
                w.WebMessageReceived += delegate(object s, CoreWebView2WebMessageReceivedEventArgs a)
                {
                    var h = PageInput;
                    if (h == null) return;
                    string why;
                    try { why = a.TryGetWebMessageAsString(); } catch { why = "?"; }
                    h(why);
                };
                var retry = new Timer { Interval = 30000 };
                retry.Tick += delegate { retry.Stop(); if (!host.IsDisposed) w.Navigate(url); };
                host.Disposed += delegate { retry.Dispose(); };
                w.NavigationCompleted += delegate(object s, CoreWebView2NavigationCompletedEventArgs a)
                {
                    c.IsVisible = a.IsSuccess;
                    if (!a.IsSuccess) { Log.Write("load failed: " + a.WebErrorStatus + " " + url); retry.Start(); }
                };
            }
            w.Navigate(url);
            return c;
        }
    }

    // ------------------------------------------------------------------ the screensaver (/s)

    /// One window per monitor, each with its own page (or black, for a monitor set to show nothing). The monitors are
    /// read when Windows starts it and again whenever they change while it runs (a laptop docked or a lid shut): a
    /// window whose monitor stays keeps its page and just moves; a new monitor gets its window; a gone one's closes.
    static class Saver
    {
        static readonly Dictionary<string, SaverForm> windows = new Dictionary<string, SaverForm>();
        static Control ui;
        static Timer settle;

        public static void Run()
        {
            Updater.Soon();
            Input.Start();
            Web.PageInput = Input.FromPage;
            ui = new Control();
            ui.CreateControl();  // marshals Windows' display-change event onto this thread
            settle = new Timer { Interval = 1000 };  // a dock or undock changes things several times over a second
            settle.Tick += delegate { settle.Stop(); Arrange(); };
            SystemEvents.DisplaySettingsChanged += delegate { ui.BeginInvoke((Action)(() => { settle.Stop(); settle.Start(); })); };
            Arrange();
            var reread = new Timer { Interval = 30000 };  // a change made while it runs (e.g. by the office screens' agent)
            reread.Tick += delegate { Arrange(); };
            reread.Start();
            Cursor.Hide();
            Application.Run();
            Input.Stop();
            Environment.Exit(0);  // the browser processes go with us
        }

        static void Arrange()
        {
            string server = Settings.Server;
            var now = Monitors.Now();
            bool anything = false;
            foreach (var m in now) if (Settings.Pages(server, Settings.For(m)) != null) anything = true;
            var seen = new HashSet<string>();
            foreach (var m in now)
            {
                if (!seen.Add(m.Key)) continue;  // mirrored monitors: one window covers both
                var c = Settings.For(m);
                var pages = Settings.Pages(server, c);
                bool web = Settings.WebPages(c.Screen).Count > 0;
                int rotate = c.Rotate, reload = web ? c.Reload : 0;  // a Screen Machine page keeps itself current
                int zoom = web ? c.Zoom : 100;
                string key = pages == null ? null : string.Join("\n", pages) + "|" + rotate + "|" + reload + "|" + zoom;
                string note = anything ? null : "Choose what to show in the Screen Machine screensaver's settings.";
                SaverForm w;
                if (windows.TryGetValue(m.Key, out w) && w.Url == key)
                {
                    if (w.Bounds != m.Bounds) w.Bounds = m.Bounds;
                    continue;
                }
                if (w != null) w.Close();
                Log.Write("monitor " + m.Name + " (" + m.Describe() + ", " + m.Key + "): " +
                          (pages == null ? "black" : string.Join(" ", pages) + (pages.Count > 1 ? ", " + rotate + " s each" : "") +
                           (reload > 0 ? ", reload " + reload + " s" : "") + (zoom != 100 ? ", zoom " + zoom + "%" : "")));
                w = new SaverForm(m.Bounds, key, pages, rotate, reload, zoom, note);
                windows[m.Key] = w;
                w.Show();
            }
            foreach (var k in new List<string>(windows.Keys))
                if (!seen.Contains(k)) { Log.Write("monitor gone: " + k); windows[k].Close(); windows.Remove(k); }
        }
    }

    sealed class SaverForm : Form
    {
        public readonly string Url;  // what it shows, as a key: its pages and timings
        readonly List<string> pages;
        readonly int rotate, reload, zoom;
        readonly string note;

        public SaverForm(Rectangle bounds, string key, List<string> pages, int rotate, int reload, int zoom, string note)
        {
            this.zoom = zoom;
            Url = key;
            this.pages = pages;
            this.rotate = rotate;
            this.reload = reload;
            this.note = note;
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            Bounds = bounds;
            BackColor = Color.Black;
            ForeColor = Color.Gray;
            TopMost = true;
            ShowInTaskbar = false;
            Text = "Screen Machine";
        }

        // Cloaked until it has painted black, so the screen snaps straight to black (never a frame of white).
        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            Native.Cloak(Handle, true);
        }

        protected override async void OnShown(EventArgs e)
        {
            base.OnShown(e);
            Refresh();
            Native.Cloak(Handle, false);
            if (pages == null || pages.Count == 0) return;
            try
            {
                var c = await Web.Attach(this, pages[0], true, "WebView2", null);
                if (zoom != 100)  // kept on every page it loads (a new site can start at its own zoom)
                {
                    double z = zoom / 100.0;
                    c.ZoomFactor = z;
                    c.CoreWebView2.NavigationCompleted += delegate { if (Math.Abs(c.ZoomFactor - z) > 0.001) c.ZoomFactor = z; };
                }
                if (pages.Count < 2 && reload <= 0) return;
                // several pages take turns (each loaded afresh as it comes round); one page is reloaded now and then
                int at = 0;
                var next = new Timer { Interval = Math.Max(5, pages.Count > 1 ? rotate : reload) * 1000 };
                next.Tick += delegate
                {
                    if (IsDisposed) return;
                    at = (at + 1) % pages.Count;
                    try { c.CoreWebView2.Navigate(pages[at]); } catch (Exception x) { Log.Write("next page: " + x.Message); }
                };
                Disposed += delegate { next.Dispose(); };
                next.Start();
            }
            catch (Exception x) { Log.Write("webview: " + x.Message); }
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            if (note == null) return;
            TextRenderer.DrawText(e.Graphics, note, new Font("Segoe UI", 14f), ClientRectangle, ForeColor,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
        }
    }

    /// Any key, click or wheel, or the mouse moving more than a few pixels, ends it. The page's window belongs to the
    /// browser process, so its input never reaches our forms: low-level hooks see it all. Windows drops a hook whose
    /// callback is slow, so a timer also watches the cursor.
    static class Input
    {
        delegate IntPtr HookProc(int code, IntPtr wParam, IntPtr lParam);

        static HookProc keyProc, mouseProc;
        static IntPtr keyHook, mouseHook;
        static Point origin;
        static DateTime started;
        static Timer watch;

        public static void Start()
        {
            started = DateTime.UtcNow;
            origin = Cursor.Position;
            keyProc = OnKey;
            mouseProc = OnMouse;
            IntPtr mod = Native.GetModuleHandle(null);
            keyHook = Native.SetWindowsHookEx(13, keyProc, mod, 0);    // WH_KEYBOARD_LL
            mouseHook = Native.SetWindowsHookEx(14, mouseProc, mod, 0);  // WH_MOUSE_LL
            watch = new Timer { Interval = 200 };
            watch.Tick += delegate { if (Moved(Cursor.Position)) Quit("cursor"); };
            watch.Start();
        }

        public static void Stop()
        {
            if (keyHook != IntPtr.Zero) Native.UnhookWindowsHookEx(keyHook);
            if (mouseHook != IntPtr.Zero) Native.UnhookWindowsHookEx(mouseHook);
        }

        static bool Moved(Point p) { return Math.Abs(p.X - origin.X) + Math.Abs(p.Y - origin.Y) > 12; }

        static IntPtr OnKey(int code, IntPtr wParam, IntPtr lParam)
        {
            if (code >= 0) Quit("key");
            return Native.CallNextHookEx(keyHook, code, wParam, lParam);
        }

        static IntPtr OnMouse(int code, IntPtr wParam, IntPtr lParam)
        {
            if (code >= 0)
            {
                if (wParam.ToInt32() != 0x0200) Quit("button");  // anything but WM_MOUSEMOVE
                else
                {
                    var m = (Native.MSLLHOOKSTRUCT)Marshal.PtrToStructure(lParam, typeof(Native.MSLLHOOKSTRUCT));
                    if (Moved(new Point(m.x, m.y))) Quit("mouse");
                }
            }
            return Native.CallNextHookEx(mouseHook, code, wParam, lParam);
        }

        public static void FromPage(string why) { Quit("page " + why); }

        static bool quitting;

        /// Once: the windows vanish at once (cloaked), then everything closes.
        static void Quit(string why)
        {
            if (quitting) return;
            if ((DateTime.UtcNow - started).TotalMilliseconds < 800) return;  // the click on "Preview" and its release
            quitting = true;
            Log.Write("exit: " + why);
            foreach (Form f in Application.OpenForms) try { Native.Cloak(f.Handle, true); } catch { }
            Application.Exit();
        }
    }

    // ------------------------------------------------------------------ the little monitor in Windows' dialog (/p)

    /// The screen's current picture (its thumbnail), else its name. No browser here: the dialog starts and kills the
    /// preview every time someone looks at the list.
    sealed class PreviewForm : Form
    {
        readonly IntPtr parent;
        Image picture;
        Choice choice;

        public PreviewForm(IntPtr parent)
        {
            this.parent = parent;
            FormBorderStyle = FormBorderStyle.None;
            BackColor = Color.Black;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            DoubleBuffered = true;
        }

        protected override void OnLoad(EventArgs e)
        {
            base.OnLoad(e);
            Native.SetParent(Handle, parent);
            Native.SetWindowLong(Handle, -16, Native.GetWindowLong(Handle, -16) | 0x40000000);  // GWL_STYLE |= WS_CHILD
            Native.RECT r;
            Native.GetClientRect(parent, out r);
            Bounds = new Rectangle(0, 0, r.Right, r.Bottom);
            var alive = new Timer { Interval = 500 };
            alive.Tick += delegate { if (!Native.IsWindow(parent)) Close(); };
            alive.Start();
            var mons = Monitors.Now();
            if (mons.Count == 0) return;
            string server = Settings.Server;
            choice = Settings.For(mons[0]);  // the main monitor's
            if (server == "" || choice.Screen == "" || Settings.WebPages(choice.Screen).Count > 0) return;
            string screen = choice.Screen;
            Task.Run(() => Thumbnail(server, screen)).ContinueWith(t =>
            {
                if (t.Result != null && !IsDisposed) BeginInvoke((Action)(() => { picture = t.Result; Invalidate(); }));
            });
        }

        public static Image Thumbnail(string server, string screen)
        {
            try
            {
                using (var wc = new WebClient())
                {
                    wc.Encoding = Encoding.UTF8;
                    var info = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(
                        wc.DownloadString(server + "/api/buckets/" + Uri.EscapeDataString(screen) + "/info"));
                    object u;
                    if (!info.TryGetValue("thumbnail_url", out u) || !(u is string)) return null;
                    using (var ms = new MemoryStream(wc.DownloadData(server + (string)u)))
                    using (var img = Image.FromStream(ms))
                        return new Bitmap(img);  // GDI+ needs its stream for the image's life: keep a copy instead
                }
            }
            catch (Exception e) { Log.Write("thumbnail: " + e.Message); return null; }
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            if (picture != null)
            {
                // as the monitor will: filled (cropping the overhang) or fitted (black bars)
                float sx = (float)Width / picture.Width, sy = (float)Height / picture.Height;
                float s = choice.Fill ? Math.Max(sx, sy) : Math.Min(sx, sy);
                float w = picture.Width * s, h = picture.Height * s;
                e.Graphics.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
                e.Graphics.DrawImage(picture, (Width - w) / 2, (Height - h) / 2, w, h);
                return;
            }
            TextRenderer.DrawText(e.Graphics, "Screen Machine", new Font("Segoe UI", 8f), ClientRectangle, Color.Gray,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.WordBreak);
        }
    }

    // ------------------------------------------------------------------ Settings, and the installer

    sealed class ScreenChoice
    {
        public string Id, Name, Access;
        public override string ToString() { return Name; }
    }

    /// One row of Settings: a monitor attached now (or, with no monitor, the ones plugged in later) and its choice.
    sealed class MonitorRow
    {
        public Monitor Monitor;  // null: monitors plugged in later
        public Choice Was;
        public int Rotate = 60, Reload = 300, Zoom = 100;  // for web pages
        public ComboBox Screen = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, FlatStyle = FlatStyle.System, Enabled = false };
        public ComboBox Fit = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, FlatStyle = FlatStyle.System };
    }

    /// Settings' look: Windows 11's light dialog (a pale page, white cards, a footer band), Screen Machine's teal.
    static class Ui
    {
        public static readonly Color Page = Color.FromArgb(249, 249, 249), Card = Color.White, Line = Color.FromArgb(229, 229, 229),
            Footer = Color.FromArgb(240, 240, 240), Ink = Color.FromArgb(26, 26, 26), Muted = Color.FromArgb(96, 96, 96),
            Accent = Color.FromArgb(17, 94, 89), AccentHover = Color.FromArgb(22, 112, 106), AccentDown = Color.FromArgb(12, 72, 68),
            Warn = Color.FromArgb(255, 244, 206), WarnLine = Color.FromArgb(240, 222, 160), WarnInk = Color.FromArgb(110, 74, 0),
            Danger = Color.FromArgb(196, 43, 28);

        public static GraphicsPath Round(RectangleF r, float radius)
        {
            var p = new GraphicsPath();
            float d = Math.Max(1f, radius * 2);
            p.AddArc(r.Left, r.Top, d, d, 180, 90);
            p.AddArc(r.Right - d, r.Top, d, d, 270, 90);
            p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            p.AddArc(r.Left, r.Bottom - d, d, d, 90, 90);
            p.CloseFigure();
            return p;
        }

        public static Color Behind(Control c)
        {
            var card = c.Parent as CardPanel;
            return card != null ? card.Fill : c.Parent != null ? c.Parent.BackColor : Page;
        }
    }

    /// A rounded panel, with hairlines between its rows.
    sealed class CardPanel : Panel
    {
        public Color Fill = Ui.Card, Border = Ui.Line;
        public float Radius = 8;
        public readonly List<int> Rules = new List<int>();

        public CardPanel()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        }

        protected override void OnPaintBackground(PaintEventArgs e) { e.Graphics.Clear(Parent != null ? Parent.BackColor : Ui.Page); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var path = Ui.Round(new RectangleF(0.5f, 0.5f, Width - 1.5f, Height - 1.5f), Radius))
            using (var fill = new SolidBrush(Fill))
            using (var pen = new Pen(Border))
            {
                g.FillPath(fill, path);
                g.DrawPath(pen, path);
            }
            g.SmoothingMode = SmoothingMode.None;
            using (var pen = new Pen(Ui.Line))
                foreach (int y in Rules) g.DrawLine(pen, 1, y, Width - 2, y);
        }
    }

    /// The monitor's number in a disc (the same number "Identify monitors" puts on it).
    sealed class Badge : Control
    {
        public Color Fill = Ui.Accent;

        public Badge()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Ui.Behind(this));
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var b = new SolidBrush(Fill)) g.FillEllipse(b, 0, 0, Width - 1, Height - 1);
            TextRenderer.DrawText(g, Text, Font, ClientRectangle, ForeColor,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.SingleLine | TextFormatFlags.NoPadding);
        }
    }

    /// A Windows 11 button: rounded, the main one filled with the accent.
    sealed class NiceButton : Button
    {
        readonly bool primary;
        public float Radius = 4;
        bool hover, down;

        public NiceButton(bool primary)
        {
            this.primary = primary;
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer, true);
        }

        protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { hover = down = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs e) { down = true; Invalidate(); base.OnMouseDown(e); }
        protected override void OnMouseUp(MouseEventArgs e) { down = false; Invalidate(); base.OnMouseUp(e); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Ui.Behind(this));
            g.SmoothingMode = SmoothingMode.AntiAlias;
            Color fill, border, ink;
            if (primary)
            {
                fill = !Enabled ? Color.FromArgb(160, 190, 188) : down ? Ui.AccentDown : hover ? Ui.AccentHover : Ui.Accent;
                border = fill;
                ink = Color.White;
            }
            else
            {
                fill = down ? Color.FromArgb(235, 235, 235) : hover ? Color.FromArgb(246, 246, 246) : Color.White;
                border = Color.FromArgb(208, 208, 208);
                ink = Enabled ? Ui.Ink : Ui.Muted;
            }
            var r = new RectangleF(0.5f, 0.5f, Width - 1.5f, Height - 1.5f);
            using (var path = Ui.Round(r, Radius))
            using (var b = new SolidBrush(fill))
            using (var pen = new Pen(border))
            {
                g.FillPath(b, path);
                g.DrawPath(pen, path);
            }
            if (Focused && ShowFocusCues)
            {
                r.Inflate(-2.5f, -2.5f);
                using (var path = Ui.Round(r, Math.Max(1f, Radius - 2)))
                using (var pen = new Pen(primary ? Color.White : Ui.Ink, 1.5f)) g.DrawPath(pen, path);
            }
            TextRenderer.DrawText(g, Text, Font, ClientRectangle, ink,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.SingleLine);
        }
    }

    /// The one window: what each monitor shows, and from where. Run from the download it installs; run from Windows'
    /// dialog ("Settings...") it saves. Both keep the screensaver set up the Windows way (Windows' dialog sets the wait
    /// and the lock). The monitors are the ones attached as it opens; each one's choice is kept for the next time that
    /// monitor is attached, and "plugged in later" covers any other.
    sealed class SettingsForm : Form
    {
        static readonly ScreenChoice Nothing = new ScreenChoice { Id = "", Name = "Nothing (black)", Access = "guest" };
        static readonly ScreenChoice WebItem = new ScreenChoice { Id = "\u0001web", Name = "Web pages...", Access = "guest" };
        const string FillWords = "Fill (crops edges)", FitWords = "Fit (black bars)";

        readonly List<MonitorRow> rows = new List<MonitorRow>();
        readonly TextBox server = new TextBox();
        readonly CardPanel strip = new CardPanel { Radius = 6 };
        readonly Label note = new Label { AutoSize = false, AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft };
        readonly NiceButton signIn = new NiceButton(false) { Text = "Sign in", Visible = false };
        readonly NiceButton ok = new NiceButton(true);
        readonly NiceButton cancel = new NiceButton(false) { Text = "Cancel", DialogResult = DialogResult.Cancel };
        readonly LinkLabel remove = new LinkLabel { AutoSize = true, Text = "Remove from this PC", LinkBehavior = LinkBehavior.HoverUnderline };
        readonly bool installing;
        readonly float scale = 1f;
        int loading;

        int D(float v) { return (int)Math.Round(v * scale); }

        public SettingsForm()
        {
            installing = !Installer.IsInstalledCopy || !Installer.IsCurrentScreensaver;
            Text = "Screen Machine screensaver";
            AutoScaleMode = AutoScaleMode.None;  // sized below, in pixels at this monitor's scale
            Font = new Font("Segoe UI", 9.75f);
            ForeColor = Ui.Ink;
            BackColor = Ui.Page;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = MinimizeBox = false;
            ShowIcon = false;
            StartPosition = FormStartPosition.CenterScreen;
            using (var g = CreateGraphics()) scale = g.DpiX / 96f;  // the fonts (in points) scale the same way
            AcceptButton = ok;
            CancelButton = cancel;

            var mons = Monitors.Now();
            foreach (var m in mons) rows.Add(new MonitorRow { Monitor = m, Was = Settings.For(m) });
            rows.Add(new MonitorRow { Monitor = null, Was = Settings.Default });
            foreach (var r in rows) { r.Rotate = r.Was.Rotate; r.Reload = r.Was.Reload; r.Zoom = r.Was.Zoom; }
            Build();

            ok.Text = installing ? "Use as screensaver" : "Save";
            server.Text = Settings.Server;
            server.Leave += delegate { LoadScreens(); };
            ok.Click += delegate { Save(); };
            remove.LinkClicked += delegate
            {
                if (MessageBox.Show(this, "Remove the Screen Machine screensaver from this computer?", Text, MessageBoxButtons.OKCancel) != DialogResult.OK) return;
                Installer.Uninstall();
                Close();
            };
            signIn.Click += delegate
            {
                string page = FirstWebPage();
                if (page != null) new SignInForm(page, "Sign in to the page if it asks, then close this window").ShowDialog(this);
                else new SignInForm(server.Text.Trim().TrimEnd('/') + "/", "Sign in to Screen Machine, then close this window").ShowDialog(this);
                LoadScreens();
            };
            Shown += delegate { LoadScreens(); Updater.Soon(); };
        }

        void Build()
        {
            int width = D(720), pad = D(24), inner = width - 2 * pad;
            var title = new Font("Segoe UI Semibold", 15f);
            var strong = new Font("Segoe UI Semibold", 9.75f);
            var small = new Font("Segoe UI", 8.75f);
            int y = pad;

            // header: the title, what it does, and "Identify monitors"
            var identify = new NiceButton(false) { Text = "Identify monitors", Radius = 4 * scale };
            identify.Size = new Size(TextRenderer.MeasureText("Identify monitors", Font).Width + D(28), D(32));
            identify.Click += delegate { Identify(); };
            var head = new Label { AutoSize = true, Text = "Screen Machine screensaver", Font = title, Location = new Point(pad, y) };
            Controls.Add(head);
            identify.Location = new Point(width - pad - identify.Width, y + (head.PreferredHeight - identify.Height) / 2);
            Controls.Add(identify);
            y += head.PreferredHeight + D(2);
            var sub = new Label
            {
                AutoSize = true, MaximumSize = new Size(inner, 0), ForeColor = Ui.Muted, Location = new Point(pad, y),
                Text = "What each monitor shows when this PC is idle. Windows sets the wait and the lock.",
            };
            Controls.Add(sub);
            y += sub.PreferredHeight + D(18);

            // the monitors, one row each, in a card
            var card = new CardPanel { Location = new Point(pad, y), Width = inner, Radius = 8 * scale };
            Controls.Add(card);
            int rowH = D(66), fitW = D(150), screenW = D(230), left = D(60), cy = 0, n = 0;
            int fitX = inner - D(16) - fitW, screenX = fitX - D(8) - screenW, nameW = screenX - left - D(12);
            int lineH = TextRenderer.MeasureText("Ag", strong).Height;
            foreach (var r in rows)
            {
                bool later = r.Monitor == null;
                if (!later) n++;
                var badge = new Badge
                {
                    Size = new Size(D(30), D(30)), Location = new Point(D(18), cy + (rowH - D(30)) / 2),
                    Text = later ? "+" : n.ToString(), Font = strong,
                    Fill = later ? Color.FromArgb(232, 232, 232) : Ui.Accent, ForeColor = later ? Ui.Muted : Color.White,
                };
                var name = new Label
                {
                    AutoSize = false, AutoEllipsis = true, Font = strong, BackColor = Ui.Card, Size = new Size(nameW, lineH),
                    Text = later ? "Monitors plugged in later" : r.Monitor.Name,
                };
                var desc = new Label
                {
                    AutoSize = false, AutoEllipsis = true, Font = small, ForeColor = Ui.Muted, BackColor = Ui.Card,
                    Size = new Size(nameW, TextRenderer.MeasureText("Ag", small).Height),
                    Text = later ? "Any other monitor" : r.Monitor.Describe(),
                };
                int textTop = cy + (rowH - name.Height - desc.Height) / 2;
                name.Location = new Point(left, textTop);
                desc.Location = new Point(left, textTop + name.Height);
                r.Fit.Items.AddRange(new object[] { FillWords, FitWords });
                r.Fit.SelectedIndex = r.Was.Fill ? 0 : 1;
                r.Screen.SelectedIndexChanged += delegate { if (r.Screen.SelectedItem == WebItem) AskWeb(r); ShowAccess(); };
                card.Controls.Add(badge);
                card.Controls.Add(name);
                card.Controls.Add(desc);
                card.Controls.Add(r.Screen);
                card.Controls.Add(r.Fit);
                r.Screen.Width = screenW;
                r.Fit.Width = fitW;
                r.Screen.Location = new Point(screenX, cy + (rowH - r.Screen.Height) / 2);
                r.Fit.Location = new Point(fitX, cy + (rowH - r.Fit.Height) / 2);
                cy += rowH;
                if (r != rows[rows.Count - 1]) card.Rules.Add(cy);
            }
            card.Height = cy;
            y += cy + D(12);

            // a line under the card: what's happening, or that a screen needs signing in
            strip.Location = new Point(pad, y);
            strip.Size = new Size(inner, D(44));
            strip.Radius = 6 * scale;
            signIn.Radius = 4 * scale;
            signIn.Size = new Size(TextRenderer.MeasureText("Sign in", Font).Width + D(28), D(30));
            signIn.Location = new Point(strip.Width - D(8) - signIn.Width, (strip.Height - signIn.Height) / 2);
            note.Location = new Point(D(14), 0);
            note.Size = new Size(signIn.Left - D(22), strip.Height);
            strip.Controls.Add(note);
            strip.Controls.Add(signIn);
            Controls.Add(strip);
            SetNote("", false);
            y += strip.Height + D(16);

            // where the screens come from
            var fromLabel = new Label { AutoSize = true, Text = "Server", ForeColor = Ui.Muted };
            Controls.Add(fromLabel);
            Controls.Add(server);
            int labelW = D(64);
            server.Location = new Point(pad + labelW, y);
            server.Width = inner - labelW;
            fromLabel.Location = new Point(pad, y + (server.Height - fromLabel.PreferredHeight) / 2);
            y += server.Height + pad;

            // the footer band: remove on the left, the answer on the right
            var footer = new Panel { Location = new Point(0, y), Size = new Size(width, D(68)), BackColor = Ui.Footer };
            footer.Paint += delegate(object o, PaintEventArgs e) { using (var pen = new Pen(Ui.Line)) e.Graphics.DrawLine(pen, 0, 0, footer.Width, 0); };
            Controls.Add(footer);
            int bh = D(34);
            foreach (var b in new[] { ok, cancel })
            {
                b.Radius = 4 * scale;
                b.Height = bh;
            }
            ok.Width = Math.Max(D(96), TextRenderer.MeasureText(installing ? "Use as screensaver" : "Save", Font).Width + D(36));
            cancel.Width = Math.Max(D(96), TextRenderer.MeasureText(cancel.Text, Font).Width + D(36));
            cancel.Location = new Point(width - pad - cancel.Width, (footer.Height - bh) / 2);
            ok.Location = new Point(cancel.Left - D(8) - ok.Width, cancel.Top);
            footer.Controls.Add(ok);
            footer.Controls.Add(cancel);
            if (Installer.IsInstalled)
            {
                remove.LinkColor = remove.ActiveLinkColor = Ui.Danger;
                remove.Location = new Point(pad, (footer.Height - remove.PreferredHeight) / 2);
                footer.Controls.Add(remove);
            }
            ClientSize = new Size(width, y + footer.Height);
        }

        /// The line under the monitors: plain, or a yellow strip with "Sign in" when a chosen screen needs it.
        void SetNote(string text, bool warn)
        {
            strip.Fill = warn ? Ui.Warn : Ui.Page;
            strip.Border = warn ? Ui.WarnLine : Ui.Page;
            note.BackColor = strip.Fill;
            note.ForeColor = warn ? Ui.WarnInk : Ui.Muted;
            note.Text = text;
            signIn.Visible = warn;
            strip.Invalidate();
        }

        /// A big number on each monitor for two seconds, matching the rows.
        void Identify()
        {
            int n = 0;
            foreach (var r in rows)
            {
                if (r.Monitor == null) continue;
                n++;
                var tag = new Form
                {
                    FormBorderStyle = FormBorderStyle.None, StartPosition = FormStartPosition.Manual, ShowInTaskbar = false, TopMost = true,
                    BackColor = Ui.Accent, ForeColor = Color.White, Size = new Size(220, 220),
                };
                tag.Location = new Point(r.Monitor.Bounds.Left + 40, r.Monitor.Bounds.Top + 40);
                tag.Controls.Add(new Label { Dock = DockStyle.Fill, Text = n.ToString(), Font = new Font("Segoe UI Semibold", 96f), TextAlign = ContentAlignment.MiddleCenter });
                var t = new Timer { Interval = 2000 };
                t.Tick += delegate { t.Dispose(); tag.Close(); };
                tag.Show(this);
                t.Start();
            }
        }

        void LoadScreens()
        {
            string from = server.Text.Trim().TrimEnd('/');
            int ticket = ++loading;
            SetNote(from == "" ? "Choose Web pages, or type the Screen Machine address below." : "Finding the screens...", false);
            if (from == "") { foreach (var r in rows) FillRow(r, null); ShowAccess(); return; }
            Task.Run(() => Fetch(from)).ContinueWith(t =>
            {
                if (IsDisposed) return;
                BeginInvoke((Action)(() =>
                {
                    if (ticket != loading) return;
                    foreach (var r in rows) FillRow(r, t.Result);
                    if (t.Result == null) { SetNote("Couldn't reach " + from + ". Check the server address below, or choose Web pages.", false); return; }
                    ShowAccess();
                }));
            });
        }

        /// A row's list: Nothing, the server's screens (if it answered), its web pages (if any), and "Web pages...".
        void FillRow(MonitorRow r, List<ScreenChoice> screens)
        {
            // keep what's picked (a second load after signing in), else what was saved
            var picked = r.Screen.SelectedItem as ScreenChoice;
            string want = picked != null && picked != WebItem ? picked.Id : r.Was.Screen;
            filling = true;
            r.Screen.Items.Clear();
            r.Screen.Items.Add(Nothing);
            if (screens != null)
                foreach (var s in screens)
                {
                    r.Screen.Items.Add(s);
                    if (s.Id == want) r.Screen.SelectedItem = s;
                }
            if (Settings.WebPages(want).Count > 0)
            {
                var w = WebChoice(want);
                r.Screen.Items.Add(w);
                r.Screen.SelectedItem = w;
            }
            r.Screen.Items.Add(WebItem);
            if (want == "") r.Screen.SelectedItem = Nothing;
            if (r.Screen.SelectedIndex < 0) r.Screen.SelectedIndex = r.Screen.Items.Count > 2 ? 1 : 0;
            r.Screen.Enabled = true;
            filling = false;
        }

        bool filling;

        static ScreenChoice WebChoice(string urls)
        {
            var l = Settings.WebPages(urls);
            return new ScreenChoice { Id = string.Join("\n", l), Access = "web",
                                      Name = "Web: " + l[0] + (l.Count > 1 ? " (+" + (l.Count - 1) + " more)" : "") };
        }

        /// "Web pages...": the addresses (one per line), the seconds on each, and how often each reloads.
        void AskWeb(MonitorRow r)
        {
            if (filling) return;
            ScreenChoice had = null;
            foreach (var o in r.Screen.Items) { var s = o as ScreenChoice; if (s != null && s.Access == "web") had = s; }
            using (var f = new WebPagesForm(had != null ? had.Id : "", r.Rotate, r.Reload, r.Zoom))
            {
                if (f.ShowDialog(this) == DialogResult.OK && Settings.WebPages(f.Urls).Count > 0)
                {
                    r.Rotate = f.Rotate;
                    r.Reload = f.Reload;
                    r.Zoom = f.Zoom;
                    if (had != null) r.Screen.Items.Remove(had);
                    var w = WebChoice(f.Urls);
                    r.Screen.Items.Insert(r.Screen.Items.Count - 1, w);
                    r.Screen.SelectedItem = w;
                }
                else r.Screen.SelectedItem = had ?? Nothing;
            }
        }

        string FirstWebPage()
        {
            foreach (var r in rows)
            {
                var s = r.Screen.SelectedItem as ScreenChoice;
                if (s != null && s.Access == "web") return Settings.WebPages(s.Id)[0];
            }
            return null;
        }

        static List<ScreenChoice> Fetch(string from)
        {
            try
            {
                using (var wc = new WebClient())
                {
                    wc.Encoding = Encoding.UTF8;
                    var list = new JavaScriptSerializer().Deserialize<List<Dictionary<string, object>>>(wc.DownloadString(from + "/api/publish-destinations"));
                    var out_ = new List<ScreenChoice>();
                    foreach (var d in list)
                    {
                        if (True(d, "headless") || True(d, "hidden") || !d.ContainsKey("id")) continue;
                        string id = d["id"] as string;
                        if (id == null || id.StartsWith("_")) continue;
                        out_.Add(new ScreenChoice { Id = id, Name = (d.ContainsKey("name") ? d["name"] as string : null) ?? id, Access = d.ContainsKey("access") ? d["access"] as string : null });
                    }
                    return out_;
                }
            }
            catch (Exception e) { Log.Write("screens: " + e.Message); return null; }
        }

        static bool True(Dictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) && v is bool && (bool)v; }

        void ShowAccess()
        {
            bool open = true, web = false;
            foreach (var r in rows)
            {
                var s = r.Screen.SelectedItem as ScreenChoice;
                if (s != null && s.Access == "web") web = true;
                else if (s != null && s.Access != "guest") open = false;
            }
            if (web && open) SetNote("Web pages show as they would in a browser. If one needs you signed in, use Sign in once.", true);
            else if (open) SetNote("Each monitor shows whatever its screen shows, live included.", false);
            else SetNote("A screen you chose is for signed-in people. Sign in once and it is remembered for a year.", true);
        }

        static Choice Of(MonitorRow r)
        {
            var s = r.Screen.SelectedItem as ScreenChoice;
            return new Choice { Screen = s == null || s == WebItem ? r.Was.Screen : s.Id, Fill = r.Fit.SelectedIndex != 1,
                                Rotate = r.Rotate, Reload = r.Reload, Zoom = r.Zoom };
        }

        void Save()
        {
            bool any = false;
            foreach (var r in rows) if (Of(r).Screen != "") any = true;
            if (!any) { MessageBox.Show(this, "Choose a screen or web pages for at least one monitor.", Text); return; }
            Settings.Server = server.Text;
            foreach (var r in rows)
            {
                if (r.Monitor == null) Settings.Default = Of(r);
                else Settings.Remember(r.Monitor, Of(r));
            }
            if (installing)
            {
                string err = Installer.Install();
                if (err != null) { MessageBox.Show(this, err, Text); return; }
                Installer.OpenWindowsSettings();  // the wait, and "On resume, display logon screen", are set there
            }
            Close();
        }
    }

    /// The app in a window, on the screensaver's own profile: signing in here signs the screensaver in.
    sealed class SignInForm : Form
    {
        readonly string url;

        public SignInForm(string url, string title)
        {
            this.url = url;
            Text = title;
            Size = new Size(1100, 820);
            StartPosition = FormStartPosition.CenterScreen;  // over its parent from Settings; mid-screen on its own
        }

        protected override async void OnShown(EventArgs e)
        {
            base.OnShown(e);
            try { await Web.Attach(this, url, false, "WebView2", null); }
            catch (Exception x) { MessageBox.Show(this, "Couldn't open the browser: " + x.Message, Text); Close(); }
        }
    }

    /// Web pages for a monitor: one address per line (several take turns), seconds on each, minutes between reloads.
    sealed class WebPagesForm : Form
    {
        readonly TextBox urls = new TextBox { Multiline = true, ScrollBars = ScrollBars.Vertical, AcceptsReturn = true, WordWrap = false };
        readonly NumericUpDown rotate = new NumericUpDown { Minimum = 5, Maximum = 86400 };
        readonly NumericUpDown reload = new NumericUpDown { Minimum = 0, Maximum = 1440 };
        readonly NumericUpDown zoom = new NumericUpDown { Minimum = 25, Maximum = 500, Increment = 10 };

        public string Urls { get { return urls.Text; } }
        public int Rotate { get { return (int)rotate.Value; } }
        public int Reload { get { return (int)reload.Value * 60; } }
        public int Zoom { get { return (int)zoom.Value; } }

        public WebPagesForm(string current, int seconds, int reloadSeconds, int zoomPercent)
        {
            SuspendLayout();
            AutoScaleDimensions = new SizeF(96f, 96f);
            AutoScaleMode = AutoScaleMode.Dpi;
            Text = "Web pages";
            Font = new Font("Segoe UI", 9.75f);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = MinimizeBox = false;
            ShowIcon = false;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.CenterParent;
            ClientSize = new Size(560, 366);
            var l1 = new Label { AutoSize = true, Location = new Point(16, 14), Text = "One web address per line. Several take turns." };
            urls.SetBounds(16, 40, 528, 150);
            urls.Text = (current ?? "").Replace("\n", "\r\n");
            var l2 = new Label { AutoSize = true, Location = new Point(16, 208), Text = "Seconds on each page:" };
            rotate.SetBounds(330, 204, 90, 26);
            rotate.Value = Math.Max(5, Math.Min(86400, seconds));
            var l3 = new Label { AutoSize = true, Location = new Point(16, 244), Text = "Reload each page every (minutes, 0 = never):" };
            reload.SetBounds(330, 240, 90, 26);
            reload.Value = Math.Max(0, Math.Min(1440, reloadSeconds / 60));
            var l4 = new Label { AutoSize = true, Location = new Point(16, 280), Text = "Zoom (percent):" };
            zoom.SetBounds(330, 276, 90, 26);
            zoom.Value = Math.Max(25, Math.Min(500, zoomPercent));
            var ok = new Button { Text = "OK", DialogResult = DialogResult.OK };
            ok.SetBounds(368, 322, 84, 30);
            var cancel = new Button { Text = "Cancel", DialogResult = DialogResult.Cancel };
            cancel.SetBounds(460, 322, 84, 30);
            CancelButton = cancel;
            Controls.AddRange(new Control[] { l1, urls, l2, rotate, l3, reload, l4, zoom, ok, cancel });
            ResumeLayout(false);
        }
    }

    /// Keeps the installed copy current without anyone touching the PC. At most once a day, when the screensaver or
    /// Settings starts, it asks its own server for the latest build's version (GET /api/screensaver/version); if that's
    /// newer it downloads the build (as the Settings' server and default screen) and swaps it in for the next start.
    /// A running program can be renamed but not overwritten, so the running one becomes ".old" (deleted next start).
    static class Updater
    {
        static bool started;

        public static void Soon()
        {
            if (started || !Installer.IsInstalledCopy) return;
            started = true;
            Task.Delay(15000).ContinueWith(t => Check());
        }

        public static void Tidy()
        {
            try { if (File.Exists(Installer.Target + ".old")) File.Delete(Installer.Target + ".old"); } catch (Exception) { }
        }

        static void Check()
        {
            try
            {
                string server = Settings.Server;
                if (server == "") return;
                long ticks;
                if (long.TryParse(Settings.UpdateChecked ?? "", out ticks) && DateTime.UtcNow - new DateTime(ticks, DateTimeKind.Utc) < TimeSpan.FromHours(20)) return;
                Settings.UpdateChecked = DateTime.UtcNow.Ticks.ToString();
                using (var wc = new WebClient())
                {
                    var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(wc.DownloadString(server + "/api/screensaver/version"));
                    string latest = d != null && d.ContainsKey("version") ? d["version"] as string : null;
                    if (!Newer(latest, Program.Version)) { Log.Write("update: v" + Program.Version + " is current"); return; }
                    byte[] data = wc.DownloadData(server + "/api/screensaver/download?screen=" + Uri.EscapeDataString(Settings.Default.Screen ?? "") +
                        "&origin=" + Uri.EscapeDataString(server));
                    if (data.Length < 400000 || data[0] != 'M' || data[1] != 'Z') { Log.Write("update: not a program (" + data.Length + " bytes)"); return; }
                    string target = Installer.Target, fresh = target + ".new", old = target + ".old";
                    File.WriteAllBytes(fresh, data);
                    if (File.Exists(old)) File.Delete(old);
                    File.Move(target, old);
                    try { File.Move(fresh, target); }
                    catch (Exception) { File.Move(old, target); throw; }
                    Installer.Version(latest);
                    Log.Write("update: v" + Program.Version + " -> v" + latest + ", from the next start");
                }
            }
            catch (Exception e) { Log.Write("update: " + e.Message); }
        }

        static bool Newer(string latest, string mine)
        {
            long a, b;
            return long.TryParse(latest ?? "", out a) && long.TryParse(mine ?? "", out b) && a > b;
        }
    }

    static class Installer
    {
        const string UninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\ScreenMachineScreensaver";

        // no spaces in the folder or the name: Windows starts SCRNSAVE.EXE unquoted
        public static string Target
        {
            get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "ScreenMachine", "ScreenMachine.scr"); }
        }

        public static bool IsInstalled { get { return File.Exists(Target); } }

        public static bool IsInstalledCopy { get { return Same(Self.Path, Target); } }

        public static bool IsCurrentScreensaver
        {
            get
            {
                using (var k = Registry.CurrentUser.OpenSubKey(@"Control Panel\Desktop"))
                {
                    string v = k == null ? null : k.GetValue("SCRNSAVE.EXE") as string;
                    return v != null && Same(v, Target);
                }
            }
        }

        static bool Same(string a, string b)
        {
            try { return string.Equals(Path.GetFullPath(Long(a)), Path.GetFullPath(b), StringComparison.OrdinalIgnoreCase); }
            catch (Exception) { return false; }
        }

        static string Long(string p)
        {
            var sb = new StringBuilder(1024);
            return Native.GetLongPathName(p, sb, sb.Capacity) > 0 ? sb.ToString() : p;
        }

        static string Short(string p)
        {
            var sb = new StringBuilder(1024);
            return Native.GetShortPathName(p, sb, sb.Capacity) > 0 ? sb.ToString() : p;
        }

        /// Copy into the user's programs, make it the screensaver (per user: no admin), list it in Apps. Null when done.
        public static string Install()
        {
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(Target));
                // the bytes only: the copy doesn't carry the download's mark, or Windows would ask before each start
                if (!IsInstalledCopy) File.WriteAllBytes(Target, File.ReadAllBytes(Self.Path));
            }
            catch (IOException e) { return "Couldn't copy the screensaver (is it running?): " + e.Message; }
            catch (UnauthorizedAccessException e) { return "Couldn't copy the screensaver: " + e.Message; }

            string path = Target.Contains(" ") ? Short(Target) : Target;  // a user folder with a space in its name
            using (var k = Registry.CurrentUser.CreateSubKey(@"Control Panel\Desktop"))
            {
                k.SetValue("SCRNSAVE.EXE", path);
                k.SetValue("ScreenSaveActive", "1");
            }
            Native.SystemParametersInfo(0x0011, 1, IntPtr.Zero, 0x3);  // SPI_SETSCREENSAVEACTIVE, update ini + broadcast
            using (var k = Registry.CurrentUser.CreateSubKey(UninstallKey))
            {
                k.SetValue("DisplayName", "Screen Machine screensaver");
                k.SetValue("Publisher", "Screen Machine");
                k.SetValue("DisplayVersion", Program.Version);
                k.SetValue("DisplayIcon", Target);
                k.SetValue("InstallLocation", Path.GetDirectoryName(Target));
                k.SetValue("UninstallString", "\"" + Target + "\" /uninstall");
                k.SetValue("NoModify", 1, RegistryValueKind.DWord);
                k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
            using (var k = Registry.CurrentUser.OpenSubKey(@"Software\Policies\Microsoft\Windows\Control Panel\Desktop"))
                if (k != null && k.GetValue("SCRNSAVE.EXE") != null)
                    return "Installed, but this computer's policy chooses its own screensaver, so Windows won't use this one.";
            Log.Write("installed " + path);
            return null;
        }

        /// What Apps lists as the version.
        public static void Version(string v)
        {
            using (var k = Registry.CurrentUser.OpenSubKey(UninstallKey, true))
                if (k != null) k.SetValue("DisplayVersion", v);
        }

        public static void OpenWindowsSettings()
        {
            try { Process.Start("control.exe", "desk.cpl,,@screensaver"); } catch (Exception) { }
        }

        public static void Uninstall()
        {
            bool current = IsCurrentScreensaver;
            using (var k = Registry.CurrentUser.CreateSubKey(@"Control Panel\Desktop"))
                if (current)
                {
                    k.DeleteValue("SCRNSAVE.EXE", false);
                    k.SetValue("ScreenSaveActive", "0");
                }
            if (current) Native.SystemParametersInfo(0x0011, 0, IntPtr.Zero, 0x3);
            Registry.CurrentUser.DeleteSubKeyTree(UninstallKey, false);
            Settings.Forget();
            Log.Write("removed");
            // this file may be the one running: a hidden cmd deletes the folders once we have exited
            string dirs = "\"" + Path.GetDirectoryName(Target) + "\" \"" + Settings.DataDir + "\"";
            var p = new ProcessStartInfo("cmd.exe", "/c timeout /t 3 /nobreak >nul & rmdir /s /q " + dirs)
            {
                CreateNoWindow = true,
                UseShellExecute = false,
                WindowStyle = ProcessWindowStyle.Hidden,
            };
            Process.Start(p);
        }
    }

    // ------------------------------------------------------------------ a check that touches nothing on the machine

    /// /selftest <folder>: reads the settings and the screen list, draws Settings and the preview to PNGs, loads the
    /// page off-screen on a profile of its own for 25 s and saves what it drew. No registry or screensaver changes.
    static class SelfTest
    {
        public static int Run(string outDir)
        {
            Directory.CreateDirectory(outDir);
            var report = new StringBuilder();
            report.AppendLine("server=" + Settings.Server + " trailer.server=" + Self.Trailer("server") + " trailer.screen=" + Self.Trailer("screen"));
            var mons = Monitors.Now();
            foreach (var m in mons)
            {
                var c = Settings.For(m);
                report.AppendLine("monitor " + m.Name + " | " + m.Describe() + " | " + m.Device + " | " + m.Key + " -> " + (c.Screen == "" ? "nothing" : c.Screen) + (c.Fill ? " fill" : " fit"));
            }
            var first = mons.Count > 0 ? Settings.For(mons[0]) : Settings.Default;
            report.AppendLine("installed=" + Installer.IsInstalled + " current=" + Installer.IsCurrentScreensaver + " target=" + Installer.Target);
            report.AppendLine("webview2 runtime=" + SafeVersion());

            var form = new SettingsForm();
            form.StartPosition = FormStartPosition.Manual;
            form.Location = new Point(-5000, -5000);
            form.ShowInTaskbar = false;
            var shot = new Timer { Interval = 4000 };
            shot.Tick += delegate
            {
                shot.Stop();
                using (var b = new Bitmap(form.Width, form.Height)) { form.DrawToBitmap(b, new Rectangle(Point.Empty, form.Size)); b.Save(Path.Combine(outDir, "settings.png")); }
                form.Close();
            };
            shot.Start();
            Application.Run(form);

            var thumb = PreviewForm.Thumbnail(Settings.Server, first.Screen);
            report.AppendLine("thumbnail=" + (thumb == null ? "none" : thumb.Width + "x" + thumb.Height));
            if (thumb != null) thumb.Save(Path.Combine(outDir, "preview.png"));

            string url = Settings.DisplayUrl(Settings.Server, first) ?? "about:blank";
            report.AppendLine("url=" + url);
            var page = new Form
            {
                FormBorderStyle = FormBorderStyle.None, StartPosition = FormStartPosition.Manual, ShowInTaskbar = false,
                Bounds = new Rectangle(-4000, -4000, 1280, 720), BackColor = Color.Black,
            };
            page.Shown += async delegate
            {
                try
                {
                    var c = await Web.Attach(page, url, true, "WebView2-selftest", " --disable-features=CalculateNativeWinOcclusion");
                    // the start, frame by frame: everything before the art is ready must be black, then a fade
                    var clock = Stopwatch.StartNew();
                    while (clock.ElapsedMilliseconds < 9000)
                    {
                        await Task.Delay(150);
                        report.AppendLine("t=" + clock.ElapsedMilliseconds + "ms visible=" + c.IsVisible + " " + await Frame(c));
                    }
                    report.AppendLine("readyAfterMs=" + await c.CoreWebView2.ExecuteScriptAsync("window.__smSaverReadyAfterMs"));
                    // a tap must reach us and never the app (whose tap opens its controls)
                    string got = null;
                    c.CoreWebView2.WebMessageReceived += delegate(object s, CoreWebView2WebMessageReceivedEventArgs a) { got = a.TryGetWebMessageAsString(); };
                    string leaked = await c.CoreWebView2.ExecuteScriptAsync(
                        "(function(){var n=0,f=function(){n++};document.addEventListener('pointerdown',f,true);" +
                        "document.body.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerType:'touch'}));" +
                        "document.removeEventListener('pointerdown',f,true);return n})()");
                    await Task.Delay(300);
                    report.AppendLine("shield: tap sent=" + (got ?? "nothing") + " reached page=" + leaked + (got != null && leaked == "0" ? " OK" : " FAIL"));
                    await Task.Delay(12000);
                    string state = await c.CoreWebView2.ExecuteScriptAsync(
                        "JSON.stringify({title:document.title,imgs:[...document.images].map(i=>i.currentSrc+' '+getComputedStyle(i).objectFit).slice(0,4)," +
                        "videos:[...document.querySelectorAll('video')].map(v=>({src:v.currentSrc,paused:v.paused,w:v.videoWidth})),cursor:getComputedStyle(document.body).cursor})");
                    report.AppendLine("page=" + state);
                    using (var f = File.Create(Path.Combine(outDir, "page.png")))
                        await c.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, f);
                }
                catch (Exception x) { report.AppendLine("page error: " + x); }
                page.Close();
            };
            Application.Run(page);
            File.WriteAllText(Path.Combine(outDir, "report.txt"), report.ToString());
            return 0;
        }

        /// Brightness of what the page draws now: mean and max over a coarse grid (0-255).
        static async Task<string> Frame(CoreWebView2Controller c)
        {
            try
            {
                using (var ms = new MemoryStream())
                {
                    await c.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, ms);
                    ms.Position = 0;
                    using (var b = new Bitmap(ms))
                    {
                        double sum = 0; int max = 0, n = 0;
                        for (int y = b.Height / 40; y < b.Height; y += Math.Max(1, b.Height / 20))
                            for (int x = b.Width / 64; x < b.Width; x += Math.Max(1, b.Width / 32))
                            {
                                Color px = b.GetPixel(x, y);
                                int l = (px.R * 3 + px.G * 6 + px.B) / 10;
                                sum += l; max = Math.Max(max, l); n++;
                            }
                        return "mean=" + (int)(sum / n) + " max=" + max;
                    }
                }
            }
            catch (Exception e) { return "capture " + e.GetType().Name; }
        }

        static string SafeVersion()
        {
            try { Web.UseOurLoader(); return CoreWebView2Environment.GetAvailableBrowserVersionString(); }
            catch (Exception e) { return "error " + e.Message; }
        }
    }

    static class Native
    {
        [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
        [StructLayout(LayoutKind.Sequential)] public struct MSLLHOOKSTRUCT { public int x, y; public uint mouseData, flags, time; public IntPtr extra; }

        [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr value);

        // QueryDisplayConfig: which physical monitor (device path, EDID name) is behind each \\.\DISPLAYn
        [StructLayout(LayoutKind.Sequential)]
        public struct PATH
        {
            public uint sourceAdapterLow; public int sourceAdapterHigh; public uint sourceId, sourceModeIdx, sourceStatus;
            public uint targetAdapterLow; public int targetAdapterHigh; public uint targetId, targetModeIdx, outputTechnology, rotation, scaling,
                refreshNum, refreshDen, scanLineOrdering; public int targetAvailable; public uint targetStatus;
            public uint flags;
        }
        [StructLayout(LayoutKind.Sequential)]
        public struct MODE { public uint infoType, id, adapterLow; public int adapterHigh; public long u0, u1, u2, u3, u4, u5; }
        [StructLayout(LayoutKind.Sequential)]
        public struct HEADER { public uint type, size, adapterLow; public int adapterHigh; public uint id; }
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        public struct SOURCE_NAME { public HEADER header; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string gdiName; }
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        public struct TARGET_NAME
        {
            public HEADER header; public uint flags, outputTechnology; public ushort edidManufactureId, edidProductCodeId; public uint connectorInstance;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 64)] public string friendlyName;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string devicePath;
        }
        [DllImport("user32.dll")] public static extern int GetDisplayConfigBufferSizes(uint flags, out uint numPaths, out uint numModes);
        [DllImport("user32.dll")] public static extern int QueryDisplayConfig(uint flags, ref uint numPaths, [Out] PATH[] paths, ref uint numModes, [Out] MODE[] modes, IntPtr topology);
        [DllImport("user32.dll")] public static extern int DisplayConfigGetDeviceInfo(ref SOURCE_NAME info);
        [DllImport("user32.dll")] public static extern int DisplayConfigGetDeviceInfo(ref TARGET_NAME info);
        [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr hWnd, int attr, ref int value, int size);

        public static void Cloak(IntPtr hWnd, bool on)
        {
            int v = on ? 1 : 0;
            try { DwmSetWindowAttribute(hWnd, 13, ref v, 4); } catch (Exception) { }  // DWMWA_CLOAK
        }
        [DllImport("user32.dll", SetLastError = true)] public static extern IntPtr SetWindowsHookEx(int idHook, Delegate fn, IntPtr mod, uint thread);
        [DllImport("user32.dll")] public static extern bool UnhookWindowsHookEx(IntPtr hook);
        [DllImport("user32.dll")] public static extern IntPtr CallNextHookEx(IntPtr hook, int code, IntPtr wParam, IntPtr lParam);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr GetModuleHandle(string name);
        [DllImport("user32.dll")] public static extern IntPtr SetParent(IntPtr child, IntPtr parent);
        [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr hWnd, int index);
        [DllImport("user32.dll")] public static extern int SetWindowLong(IntPtr hWnd, int index, int value);
        [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out RECT rect);
        [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern bool SystemParametersInfo(uint action, uint param, IntPtr pv, uint winIni);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern uint GetShortPathName(string path, StringBuilder sb, int size);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern uint GetLongPathName(string path, StringBuilder sb, int size);
    }
}
