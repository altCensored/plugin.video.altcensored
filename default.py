"""altCensored for Kodi: videos, channels and playlists. The server does sorting and file lookup."""
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, quote, urlencode
from urllib.request import Request, urlopen

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin

BASE, HANDLE = sys.argv[0], int(sys.argv[1])
API = 'https://altcensored.com/api/v1'
AGENT = 'plugin.video.altcensored/0.9.0'
PER_PAGE = 50
VIDEO_INFO = 'thumbnail,description,viewcount'
CHANNEL_INFO = 'thumbnail,description'
EXTENSIONS = ('.mp4', '.webm', '.mkv', '.ogv')


def notify(message):
    xbmcgui.Dialog().ok('altCensored', message)


def api(path, say=notify):
    """The JSON answer, or None after telling the user what went wrong."""
    key = xbmcaddon.Addon().getSetting('api_key').strip()
    if not key:
        notify('Enter your API key in the add-on settings.')
        return None
    try:
        with urlopen(Request(API + path, headers={'X-API-Key': key, 'User-Agent': AGENT}), timeout=30) as r:
            return json.load(r)
    except HTTPError as e:
        try:
            say(json.load(e)['message'])
        except (ValueError, KeyError):
            say(f'The server answered {e.code}.')
    except (URLError, OSError, ValueError) as e:
        say(f'Cannot reach altCensored: {e}')
    return None


def toast(message):
    xbmcgui.Dialog().notification('altCensored', message)


def find_file(url):
    """The server gives the address without the extension: try each, as the web player does."""
    for ext in EXTENSIONS:
        try:
            with urlopen(Request(url + ext, headers={'Range': 'bytes=0-0', 'User-Agent': AGENT}), timeout=30):
                return url + ext
        except (URLError, OSError):
            pass
    return None


def link(**params):
    return BASE + '?' + urlencode(params)


def set_art(item, url):
    if url:
        item.setArt({'thumb': url, 'icon': url, 'poster': url})


def lines(*parts):
    return '\n'.join(p for p in parts if p)


def add_video(v):
    title = v['title'] or v['id']
    item = xbmcgui.ListItem(label=title)
    tag = item.getVideoInfoTag()
    tag.setMediaType('video')
    tag.setTitle(title)
    tag.setDuration(v['duration'] or 0)
    tag.setFirstAired(v['uploaddate'] or '')
    views = v.get('viewcount')
    tag.setPlot(lines(v['channelname'],
                      v['uploaddate'] and f"Uploaded {v['uploaddate']}",
                      v['deleteddate'] and f"Removed {v['deleteddate']}",
                      views and f'{views:,} views',
                      v.get('description') and '\n' + v['description']))
    set_art(item, v.get('thumbnail'))
    item.setProperty('IsPlayable', 'true')
    xbmcplugin.addDirectoryItem(HANDLE, link(play=v['id']), item, False)


def add_folder(label, art=None, plot='', **params):
    item = xbmcgui.ListItem(label=label)
    if plot:
        item.getVideoInfoTag().setPlot(plot)
    set_art(item, art)
    xbmcplugin.addDirectoryItem(HANDLE, link(**params), item, True)


def add_playlist(row):
    add_folder(f'{row["title"]} ({row["videocount"]})', art=row.get('thumbnail'), playlist=row['id'],
               plot=lines(f"{row['videocount']} videos", row['updated'] and f"Updated {row['updated'][:10]}",
                          row['description'] and '\n' + row['description']))


def add_channel(c):
    subs = c.get('subcount')
    add_folder(c['name'] or c['id'], art=c.get('thumbnail'), channel=c['id'],
               plot=lines(f"{c['videocount']:,} videos here",
                          subs and f'{subs:,} subscribers',
                          c['deleteddate'] and f"Deleted {c['deleteddate']}",
                          c.get('description') and '\n' + c['description']))


def menu():
    xbmcplugin.setPluginCategory(HANDLE, 'version ' + xbmcaddon.Addon().getAddonInfo('version'))
    for label in ('Videos', 'Channels', 'Playlists'):
        add_folder(label, menu=label.lower())
    xbmcplugin.addDirectoryItem(HANDLE, link(search='ask'), xbmcgui.ListItem(label='Search'), False)
    xbmcplugin.endOfDirectory(HANDLE)


def channels_menu():
    add_folder('Channels All', menu='sorts')
    add_folder('Channels Deleted', menu='sorts', deleted=1)
    xbmcplugin.endOfDirectory(HANDLE)


def playlists_menu():
    add_folder('Newest', playlists='list', sort='newest')
    add_folder('Popular', playlists='list', sort='popular')
    add_folder('My Playlists', playlists='mine')
    xbmcplugin.endOfDirectory(HANDLE)


def section(params):
    """The name shown beside Kodi's own "Videos" heading on channel and playlist screens."""
    kinds = (params.get('menu'), params.get('list'), params.get('type'))
    if 'channel' in params or 'channels' in kinds or 'sorts' in kinds:
        return 'Channels'
    if 'playlists' in params or 'playlist' in params or 'playlists' in kinds:
        return 'Playlists'
    return None


def sort_menu(kind, deleted=None):
    """The orders of the videos folder or of one of the two channel folders."""
    for sort in ('latest', 'newest', 'popular') + (('trending',) if kind == 'videos' else ()):
        params = {'list': kind, 'sort': sort}
        if deleted:
            params['deleted'] = deleted
        add_folder(sort.title(), **params)
    xbmcplugin.endOfDirectory(HANDLE)


def channel_menu(channel_id):
    for label, sort in (('Popular videos', 'popular'), ('Newest videos', 'newest')):
        add_folder(label, list='videos', sort=sort, channel=channel_id)
    xbmcplugin.endOfDirectory(HANDLE)


def listing(kind, sort, page, channel_id=None, deleted=None):
    """One page of videos or channels, in the server's order."""
    path = f'/channels/{quote(channel_id, safe="")}/videos' if channel_id else f'/{kind}/list'
    columns = VIDEO_INFO if kind == 'videos' else CHANNEL_INFO
    query = {'sort': sort, 'page': page, 'columns': columns}
    if deleted:
        query['deleted'] = deleted
    rows = api(f'{path}?{urlencode(query)}')
    if rows is None:
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    if kind == 'videos':
        xbmcplugin.setContent(HANDLE, 'videos')
    if channel_id and playable(rows):
        xbmcplugin.addDirectoryItem(HANDLE, link(play_page=channel_id, sort=sort, page=page),
                                    xbmcgui.ListItem(label='Play all'), False)
    for row in rows:
        if kind == 'channels':
            add_channel(row)
        elif row['ac']['available'] or row['ia']['available']:
            add_video(row)
    if len(rows) == PER_PAGE:
        more = {'list': kind, 'sort': sort, 'page': page + 1}
        if channel_id:
            more['channel'] = channel_id
        if deleted:
            more['deleted'] = deleted
        add_folder('Next page', **more)
    xbmcplugin.endOfDirectory(HANDLE)


def playlists(which, sort, page):
    """Public playlists ('list') or the key owner's ('mine')."""
    rows = api(f'/playlists/{which}?{urlencode({"sort": sort, "page": page})}')
    if rows is None:
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    for row in rows:
        add_playlist(row)
    if len(rows) == PER_PAGE:
        add_folder('Next page', playlists=which, sort=sort, page=page + 1)
    xbmcplugin.endOfDirectory(HANDLE)


def playlist_rows(playlist_id, page):
    return api(f'/playlists/{quote(playlist_id, safe="")}/videos?{urlencode({"page": page, "columns": VIDEO_INFO})}')


def playable(rows):
    return [r for r in rows if r['ac']['available'] or r['ia']['available']]


def playlist(playlist_id, page):
    rows = playlist_rows(playlist_id, page)
    if rows is None:
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    xbmcplugin.setContent(HANDLE, 'videos')
    if page == 1 and playable(rows):
        xbmcplugin.addDirectoryItem(HANDLE, link(play_all=playlist_id), xbmcgui.ListItem(label='Play all'), False)
    for row in playable(rows):
        add_video(row)
    if len(rows) == PER_PAGE:
        add_folder('Next page', playlist=playlist_id, page=page + 1)
    xbmcplugin.endOfDirectory(HANDLE)


def add_to_queue(queue, rows):
    """Queue add-on addresses: each video's file is looked up when its turn comes."""
    for row in playable(rows):
        title = row['title'] or row['id']
        item = xbmcgui.ListItem(label=title)
        item.getVideoInfoTag().setTitle(title)
        item.setProperty('IsPlayable', 'true')
        queue.add(link(play=row['id'], queued=1), item)


def new_queue():
    queue = xbmc.PlayList(xbmc.PLAYLIST_VIDEO)
    queue.clear()
    return queue


def start(queue):
    if queue.size():
        xbmc.Player().play(queue)


def play_all(playlist_id):
    queue = new_queue()
    page = 1
    while True:
        rows = playlist_rows(playlist_id, page)
        if rows is None:
            return
        add_to_queue(queue, rows)
        if len(rows) < PER_PAGE:
            break
        page += 1
    start(queue)


def channel_rows(channel_id, sort, page):
    query = urlencode({'sort': sort, 'page': page, 'columns': VIDEO_INFO})
    return api(f'/channels/{quote(channel_id, safe="")}/videos?{query}')


def play_page(channel_id, sort, page):
    """The 50 videos of one channel page: a big channel has thousands, too many to queue."""
    rows = channel_rows(channel_id, sort, page)
    if rows is not None:
        queue = new_queue()
        add_to_queue(queue, rows)
        start(queue)


def ask_search():
    text = xbmcgui.Dialog().input('Search').strip()
    if text:
        xbmc.executebuiltin(f'Container.Update({link(q=text)})')


def search(q, kind=None, page=1):
    """The three result counts, or one page of one kind."""
    params = {'q': q, 'page': page}
    if kind:
        params['type'] = kind
        params['columns'] = CHANNEL_INFO if kind == 'channels' else VIDEO_INFO
        if kind == 'playlists':
            del params['columns']
    found = api(f'/search?{urlencode(params)}')
    if found is None:
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    if kind is None:
        for name, label in (('videos', 'Videos'), ('channels', 'Channels'), ('playlists', 'Playlists')):
            add_folder(f'{label} ({found[name]:,})', q=q, type=name)
        note = found['corrected'] or (found['similar'] and 'similar spellings')
        if note:
            xbmcplugin.setPluginCategory(HANDLE, f'Showing results for {note}')
    else:
        if kind == 'videos':
            xbmcplugin.setContent(HANDLE, 'videos')
        for row in found['results']:
            if kind == 'channels':
                add_channel(row)
            elif kind == 'playlists':
                add_playlist(row)
            elif row['ac']['available'] or row['ia']['available']:
                add_video(row)
        if page * PER_PAGE < found[kind]:
            add_folder('Next page', q=q, type=kind, page=page + 1)
    xbmcplugin.endOfDirectory(HANDLE)


def play(video_id, queued=False):
    say = toast if queued else notify
    answer = api(f'/videos/{quote(video_id, safe="")}/play', say)
    url = find_file(answer['url']) if answer else None
    if answer and url is None:
        say('No playable file found.')
    xbmcplugin.setResolvedUrl(HANDLE, url is not None, xbmcgui.ListItem(path=url or '', offscreen=True))


def main():
    params = dict(parse_qsl(sys.argv[2].lstrip('?')))
    if section(params):
        xbmcplugin.setPluginCategory(HANDLE, section(params))
    if 'search' in params:
        ask_search()
    elif 'q' in params:
        search(params['q'], params.get('type'), int(params.get('page', 1)))
    elif 'play_page' in params:
        play_page(params['play_page'], params['sort'], int(params['page']))
    elif 'play' in params:
        play(params['play'], 'queued' in params)
    elif 'play_all' in params:
        play_all(params['play_all'])
    elif 'playlists' in params:
        playlists(params['playlists'], params.get('sort', 'newest'), int(params.get('page', 1)))
    elif 'playlist' in params:
        playlist(params['playlist'], int(params.get('page', 1)))
    elif params.get('menu') == 'videos':
        sort_menu('videos')
    elif params.get('menu') == 'channels':
        channels_menu()
    elif params.get('menu') == 'playlists':
        playlists_menu()
    elif params.get('menu') == 'sorts':
        sort_menu('channels', params.get('deleted'))
    elif 'list' in params:
        listing(params['list'], params['sort'], int(params.get('page', 1)), params.get('channel'),
                params.get('deleted'))
    elif 'channel' in params:
        channel_menu(params['channel'])
    else:
        menu()


main()
