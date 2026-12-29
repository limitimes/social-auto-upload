"""验证 Web 发布参数到四个平台上传器的映射，不登录、不启动浏览器。"""
import unittest
from datetime import date, timedelta
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


@unittest.skipUnless(find_spec('playwright'), 'Web dependencies are not installed')
class WebPostVideoTests(unittest.TestCase):
    def setUp(self):
        from myUtils import postVideo

        self.web = postVideo
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for folder, names in [('videoFile', ['1.mp4', '2.mov', 'cover.jpg']),
                              ('cookiesFile', ['a.json', 'b.json'])]:
            (self.root / folder).mkdir()
            for name in names:
                (self.root / folder / name).touch()
        base = patch.object(postVideo, 'BASE_DIR', self.root)
        base.start()
        self.addCleanup(base.stop)
        self.args = ('标题', ['2.mov', '1.mp4'], ['旅行'], ['a.json', 'b.json'])

    def test_order_and_dates_per_video_across_all_platforms(self):
        # 使用真实构造器，只替换浏览器入口，确保入参和策略没有错位。
        for handler, uploader in [(self.web.post_video_tencent, self.web.TencentVideo),
                                  (self.web.post_video_DouYin, self.web.DouYinVideo),
                                  (self.web.post_video_ks, self.web.KSVideo),
                                  (self.web.post_video_xhs, self.web.XiaoHongShuVideo)]:
            with self.subTest(handler=handler.__name__), patch.object(uploader, 'main', autospec=True) as main:
                handler(*self.args, None, True, 1, [9], 1)
                apps = [call.args[0] for call in main.await_args_list]
                self.assertEqual([(Path(app.file_path).name, Path(app.account_file).name) for app in apps],
                                 [(video, account) for video in self.args[1] for account in self.args[3]])
                for index, app in enumerate(apps):
                    self.assertEqual(app.publish_strategy, 'scheduled')
                    self.assertEqual(app.publish_date.date(), date.today() + timedelta(days=2 + index // 2))
                    self.assertEqual(app.publish_date.hour, 9)

    def test_tencent_draft_and_douyin_cover(self):
        with patch.object(self.web.TencentVideo, 'main', autospec=True) as main:
            self.web.post_video_tencent(*self.args, None, False, 1, [], 0, True)
            app = main.await_args.args[0]
            self.assertTrue(app.is_draft)
            self.assertEqual(app.publish_strategy, 'immediate')
            self.assertEqual(app.publish_date, 0)
        with patch.object(self.web.DouYinVideo, 'main', autospec=True) as main:
            self.web.post_video_DouYin(*self.args, None, True, 2, [9, 16], 0,
                                       'cover.jpg', 'https://example.com', '商品')
            app = main.await_args.args[0]
            self.assertEqual(Path(app.thumbnail_landscape_path), self.root / 'videoFile' / 'cover.jpg')
            self.assertEqual((app.productLink, app.productTitle), ('https://example.com', '商品'))
            self.assertEqual(app.publish_date.hour, 16)
            self.assertEqual(app.publish_date.date(), date.today() + timedelta(days=1))

    def test_invalid_tasks_do_not_start(self):
        with patch.object(self.web, 'DouYinVideo') as uploader:
            for name in ('../cover.jpg', r'..\cover.jpg', '1.mp4', 'missing.png',
                         str(self.root / 'videoFile' / 'cover.jpg')):
                with self.subTest(cover=name), self.assertRaises(ValueError):
                    self.web.post_video_DouYin(*self.args, thumbnail_path=name)
            with self.assertRaises(ValueError):
                self.web.post_video_DouYin('标题', ['1.mp4', '../2.mov'], [], ['a.json'])
            with self.assertRaises(ValueError):
                self.web.post_video_DouYin('标题', ['1.mp4'], [], ['a.json', '../b.json'])
            uploader.assert_not_called()
        with patch.object(self.web, 'TencentVideo') as uploader:
            for hours in ([24], [9, 9], ['10:00']):
                with self.assertRaises(ValueError):
                    self.web.post_video_tencent(*self.args, enableTimer=True, daily_times=hours)
            with self.assertRaises(ValueError):
                self.web.post_video_tencent(*self.args, enableTimer=True, is_draft=True)
            uploader.assert_not_called()

    def test_failure_stops_remaining_uploads(self):
        with patch.object(self.web.KSVideo, 'main', autospec=True, side_effect=[None, False]) as main:
            with self.assertRaises(RuntimeError):
                self.web.post_video_ks(*self.args)
            self.assertEqual(main.await_count, 2)
