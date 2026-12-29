import asyncio
from pathlib import Path

from conf import BASE_DIR
from uploader.base_video import BaseVideoUploader
from uploader.douyin_uploader.main import DouYinVideo
from uploader.ks_uploader.main import KSVideo
from uploader.tencent_uploader.main import TencentVideo
from uploader.xiaohongshu_uploader.main import XiaoHongShuVideo
from utils.constant import TencentZoneTypes
from utils.files_times import generate_schedule_time_next_day


def _library_file(directory, filename, extensions):
    # Web 接口只接受素材库或账号库中的文件名，不允许绝对路径、子目录或链接越界。
    if (not isinstance(filename, str) or not filename or any(c in filename for c in '/\\:\0')
            or Path(filename).suffix.lower() not in extensions):
        raise ValueError('文件名或格式不受支持，请从素材库和账号列表重新选择')
    root = (Path(BASE_DIR) / directory).resolve()
    path = (root / filename).resolve()
    if path.parent != root or path.suffix.lower() not in extensions or not path.is_file():
        raise ValueError('找不到所选素材或账号文件，请刷新后重新选择')
    return path


def _post_videos(uploader, title, files, tags, accounts, timer, per_day, hours, start_days, **options):
    # 在首个上传动作前核对整组文件，避免中途才发现后面的素材不可用。
    if not isinstance(files, list) or not files or not isinstance(accounts, list) or not accounts:
        raise ValueError('请提供非空的视频和账号列表')
    videos = [_library_file('videoFile', name, BaseVideoUploader.SUPPORTED_VIDEO_EXTENSIONS) for name in files]
    cookies = [_library_file('cookiesFile', name, {'.json'}) for name in accounts]
    # 兼容旧页面的 0/1，避免把字符串 'false' 当成启用定时。
    if timer not in (None, False, True):
        raise ValueError('enableTimer 必须是布尔值或 0/1')
    if timer:
        if options.get('is_draft'):
            raise ValueError('保存草稿不能同时定时发布')
        start_days = 0 if start_days is None else start_days
        per_day = 1 if per_day is None else per_day
        if type(start_days) is not int or start_days < 0 or type(per_day) is not int or per_day < 1:
            raise ValueError('请检查定时起始天数和每天发布数量')
        if hours is not None and (not isinstance(hours, list)
                                  or any(type(h) is not int or not 0 <= h <= 23 for h in hours)
                                  or len(set(hours)) != len(hours)):
            raise ValueError('定时时段需为不重复的整数小时（0 至 23）')
        dates = generate_schedule_time_next_day(len(videos), per_day, hours, start_days=start_days)
        for date in dates:
            BaseVideoUploader.validate_publish_date(date)
    else:
        dates = [0] * len(videos)

    # 四个平台使用相同策略名；仅传日期不会启用定时发布。
    for video, date in zip(videos, dates, strict=True):
        for cookie in cookies:
            app = uploader(title=title, file_path=str(video), tags=tags or [], publish_date=date,
                           account_file=str(cookie), publish_strategy='scheduled' if timer else 'immediate',
                           **options)
            if asyncio.run(app.main()) is False:
                raise RuntimeError('上传器未完成任务，请前往平台核实')


def post_video_tencent(title, files, tags, account_file, category=TencentZoneTypes.LIFESTYLE.value,
                       enableTimer=False, videos_per_day=1, daily_times=None, start_days=0, is_draft=False):
    if not isinstance(is_draft, bool):
        raise ValueError('isDraft 必须是布尔值')
    _post_videos(TencentVideo, title, files, tags, account_file, enableTimer, videos_per_day, daily_times,
                 start_days, category=category, is_draft=is_draft)


def post_video_DouYin(title, files, tags, account_file, category=TencentZoneTypes.LIFESTYLE.value,
                      enableTimer=False, videos_per_day=1, daily_times=None, start_days=0,
                      thumbnail_path='', productLink='', productTitle=''):
    cover = None
    if thumbnail_path:
        cover = str(_library_file('videoFile', thumbnail_path, BaseVideoUploader.SUPPORTED_IMAGE_EXTENSIONS))
    _post_videos(DouYinVideo, title, files, tags, account_file, enableTimer, videos_per_day, daily_times,
                 start_days, thumbnail_landscape_path=cover, productLink=productLink, productTitle=productTitle)


def post_video_ks(title, files, tags, account_file, category=TencentZoneTypes.LIFESTYLE.value,
                  enableTimer=False, videos_per_day=1, daily_times=None, start_days=0):
    _post_videos(KSVideo, title, files, tags, account_file, enableTimer, videos_per_day, daily_times, start_days)


def post_video_xhs(title, files, tags, account_file, category=TencentZoneTypes.LIFESTYLE.value,
                   enableTimer=False, videos_per_day=1, daily_times=None, start_days=0):
    _post_videos(XiaoHongShuVideo, title, files, tags, account_file, enableTimer, videos_per_day, daily_times, start_days)
