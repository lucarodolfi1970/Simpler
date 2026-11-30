using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Simpler
{
    /// <summary>(1.79.3, Luca: «togliendo free model e mettendo qualcosa che però posso gestire io dal sito … se qualcuno
    /// non ha internet non deve esserci un errore, mettiamo altro di predefinito») The tiles of the start box that the site
    /// decides (SiteNews: rodluc.com/simpler/inapp/news.json), where «Modelli gratuiti» was - which comes back when the
    /// site has nothing for this version, or was never reached. A tile opens its page in the space of the view (as the
    /// roadmap: only rodluc.com/simpler/inapp/ inside), or in the browser (rodluc.com, github.com).</summary>
    public sealed partial class MainWindow
    {
        static readonly Geometry NewsIcon = Geometry.Parse("M4 5h16v14H4z M7 9h10 M7 12h10 M7 15h6");

        /// <summary>The tiles of the site for this version and language, from what is kept on the PC (nothing: none).</summary>
        List<FrameworkElement> NewsTiles()
        {
            var outp = new List<FrameworkElement>();
            List<SiteNews.Item> items;
            try { items = SiteNews.Cached(SettingsDialog.Version, L.Lang == "en" ? "en" : "it", DateTime.Today); }
            catch { return outp; }
            foreach (var it in items) outp.Add(NewsTile(it));
            return outp;
        }

        FrameworkElement NewsTile(SiteNews.Item it)
        {
            System.Windows.Media.Imaging.BitmapImage? img = null;
            try
            {
                var bmp = new System.Windows.Media.Imaging.BitmapImage();
                bmp.BeginInit(); bmp.CacheOption = System.Windows.Media.Imaging.BitmapCacheOption.OnLoad; bmp.DecodePixelWidth = 300;
                bmp.UriSource = new Uri(SiteNews.PictureFile(it.Picture)); bmp.EndInit(); bmp.Freeze();
                img = bmp;
            }
            catch { img = null; }          // (a picture that does not open: the gradient with the icon)
            var pic = new Border
            {
                Width = 128, Height = 72, CornerRadius = new CornerRadius(6), BorderThickness = new Thickness(1), BorderBrush = Theme.B(Theme.Line),
                Background = img != null ? new ImageBrush(img) { Stretch = Stretch.UniformToFill } : new LinearGradientBrush(Theme.C("#1D3766"), Theme.C("#3A2A12"), 35),
            };
            if (img == null)
            {
                var ic = Theme.Icon(NewsIcon, Theme.Warm, 30, 1.6);
                ic.HorizontalAlignment = HorizontalAlignment.Center; ic.VerticalAlignment = VerticalAlignment.Center;
                pic.Child = ic;
            }
            var cap = new TextBlock { Text = it.Title, FontSize = 11.5, Foreground = Theme.B(Theme.TextSoft), MaxWidth = 140,
                                      TextTrimming = TextTrimming.CharacterEllipsis, Margin = new Thickness(0, 4, 0, 0), HorizontalAlignment = HorizontalAlignment.Center };
            var tile = new StackPanel { Margin = new Thickness(14, 0, 0, 0), VerticalAlignment = VerticalAlignment.Center, Cursor = System.Windows.Input.Cursors.Hand,
                                        Background = Brushes.Transparent,
                                        ToolTip = it.Inside ? L.T("Dal sito di Simpler. La pagina si apre qui, nello spazio della vista: «Torna alla scena» la chiude")
                                                            : L.T("Dal sito di Simpler: si apre nel browser") };
            tile.Children.Add(pic);
            tile.Children.Add(cap);
            tile.MouseEnter += (_, __) => pic.BorderBrush = Theme.B(Theme.Accent);
            tile.MouseLeave += (_, __) => pic.BorderBrush = Theme.B(Theme.Line);
            tile.MouseLeftButtonUp += async (_, e) =>
            {
                e.Handled = true;
                AppLog.Write("site news: open " + it.Id);
                if (!it.Inside) { UpdateCheck.Open(it.Page); return; }
                await OpenSitePage(new SitePage(it.Page, "/simpler/inapp/", it.Title, NewsIcon, "Apro la pagina…",
                    "«Torna alla scena» chiude la pagina", "Chiude la pagina e torna alla vista con la scena",
                    "La pagina non è raggiungibile ora", "news " + it.Id, Array.Empty<string>()));
            };
            return tile;
        }

        /// <summary>A little after the start, in the background: news.json read again (with «Controlla automaticamente gli
        /// aggiornamenti» on); when the tiles changed and the start box is open, it is drawn again.</summary>
        void StartSiteNews()
        {
            if (!Settings.Load().UpdateCheck) return;
            _ = Task.Run(async () =>
            {
                await Task.Delay(TimeSpan.FromSeconds(10));
                if (!await SiteNews.Refresh(SettingsDialog.Version, DateTime.Today)) return;
                await Dispatcher.InvokeAsync(() => { if (_libraryTab == "story") RenderLibrary(); });
            });
        }
    }
}
