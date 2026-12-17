/** Erfundene Einträge für die Tests. */
import type { Album, Download, Track } from '../api/client'

export function makeDownload(changes: Partial<Download> = {}): Download {
  return {
    id: 1,
    track_id: '1',
    title: 'DNA',
    artist: 'Huebi',
    album: 'Zukunft',
    album_id: '70',
    cover_url: null,
    duration_ms: 180_000,
    source: null,
    source_id: null,
    status: 'done',
    error: null,
    file_path: '/music/dna.m4a',
    youtube_id: null,
    created_at: '2026-12-16 12:00:00',
    finished_at: null,
    genre: null,
    username: null,
    ...changes,
  }
}

export function makeTrack(changes: Partial<Track> = {}): Track {
  return {
    type: 'track',
    id: '1',
    title: 'DNA',
    artists: ['Huebi'],
    artist_ids: ['7'],
    album: 'Zukunft',
    album_id: '70',
    album_type: 'album',
    album_artist: 'Huebi',
    album_artists: ['Huebi'],
    cover: null,
    duration_ms: 180_000,
    track_number: 1,
    disc_number: 1,
    total_tracks: 12,
    year: '2026',
    isrc: null,
    explicit: false,
    url: null,
    preview: true,
    partial: false,
    ...changes,
  }
}

export function makeAlbum(changes: Partial<Album> = {}): Album {
  return {
    type: 'album',
    id: '70',
    title: 'Zukunft',
    subtitle: 'Huebi',
    cover: null,
    year: '2026',
    release_date: '2026-01-01',
    total_tracks: 12,
    release_type: 'album',
    ...changes,
  }
}
