"""Exportación MP4 segura con FFmpeg y validación previa de sincronización."""
from __future__ import annotations
import json
import logging
import math
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import textwrap
from pathlib import Path
from app.utils.system import system_environment
from typing import Callable
from app.services.synchronization.timeline import subtitle_text, validate_clip, validate_cues, validate_cuts
from app.services.synchronization.annotations import validate_annotations, visible_intervals


log = logging.getLogger(__name__)


class ExportCancelled(Exception):
    """Señala una cancelación sin publicar el archivo final."""


def media_info(path: Path) -> dict:
    """Consulta pistas y duración con FFprobe; no modifica el archivo."""
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)], capture_output=True, text=True, check=True, env=system_environment())
    return json.loads(result.stdout)


def build_job(job: dict, video: dict, audio: dict) -> dict:
    """Valida rutas, tiempos y opciones, evitando recortar la locución."""
    source, voice, output = (Path(job[k]) for k in ('source', 'voice', 'output'))
    if not source.is_file() or not voice.is_file(): raise ValueError('No se encuentra el video o la locución.')
    if output.exists() or output.resolve() in (source.resolve(), voice.resolve()): raise ValueError('El destino ya existe o coincide con un archivo original.')
    if output.suffix.lower() != '.mp4': raise ValueError('El destino debe terminar en .mp4.')
    if not output.parent.is_dir(): raise ValueError('La carpeta de destino no existe.')
    if shutil.disk_usage(output.parent).free < 64 * 1024 * 1024: raise ValueError('Hay menos de 64 MB libres en el destino.')
    if not any(s.get('codec_type') == 'video' for s in video.get('streams', [])): raise ValueError('El archivo fuente no contiene video.')
    if not any(s.get('codec_type') == 'audio' for s in audio.get('streams', [])): raise ValueError('La locución no contiene audio.')
    duration = float(video['format']['duration']); voice_duration = float(audio['format']['duration'])
    start, end, offset = (float(job[k]) for k in ('start', 'end', 'offset'))
    validate_clip(start, end, duration)
    if not math.isfinite(voice_duration) or voice_duration <= 0 or not math.isfinite(offset): raise ValueError('Duración o posición de locución inválida.')
    if offset < start - 0.001:
        raise ValueError('La locución comienza antes del recorte. Ajustá su posición para evitar cortar palabras.')
    extension = max(0.0, offset + voice_duration - end)
    if extension > 0.001 and not job.get('extend_last_frame'):
        raise ValueError(f'La locución ({voice_duration:.2f} s desde {offset:.2f} s) no entra completa en el recorte ({start:.2f}–{end:.2f} s). Ajustá la sincronización o extendé el último fotograma.')
    if extension > 300: raise ValueError('La extensión del último fotograma supera los 300 segundos.')
    if extension <= 0.001: extension = 0.0
    cuts = validate_cuts(job.get('cuts', []), start, end)
    annotations = validate_annotations(job.get('annotations', []), duration)
    for a, b in cuts:
        if a < offset + voice_duration and b > offset:
            raise ValueError('Un corte atraviesa la locución. Ajustalo para no cortar palabras.')
    removed = sum(b-a for a, b in cuts)
    removed_before_voice = sum(b-a for a, b in cuts if b <= offset)
    if job.get('resolution') not in ('original', '1080'): raise ValueError('Resolución inválida.')
    if int(job.get('crf', 23)) not in range(18, 31): raise ValueError('Calidad inválida.')
    fps = int(job.get('fps', 0))
    if fps not in (0, 24, 25, 30, 60): raise ValueError('Frecuencia de fotogramas inválida.')
    watermark = job.get('watermark')
    if watermark:
        if not isinstance(watermark, dict): raise ValueError('Marca de agua inválida.')
        logo = Path(watermark.get('logo', ''))
        if not logo.is_file(): raise ValueError('No se encuentra la imagen de la marca de agua.')
        if watermark.get('position') not in ('top_left', 'top_right', 'bottom_left', 'bottom_right'): raise ValueError('Posición de marca de agua inválida.')
        if not 5 <= int(watermark.get('size', 0)) <= 40 or not 10 <= int(watermark.get('opacity', 0)) <= 100: raise ValueError('Tamaño u opacidad de marca de agua inválidos.')
    subtitle_mode = job.get('subtitle_mode', 'selectable' if job.get('subtitles') else 'none')
    if subtitle_mode not in ('none', 'selectable', 'burn'): raise ValueError('Modo de subtítulos inválido.')
    style = job.get('subtitle_style', {})
    if not isinstance(style, dict): raise ValueError('Estilo de subtítulos inválido.')
    if style.get('font', 'DejaVu Sans') not in ('DejaVu Sans', 'DejaVu Serif') or style.get('color', 'white') not in ('white', 'yellow') or style.get('position', 'bottom') not in ('top', 'bottom') or style.get('background', 'outline') not in ('outline', 'box') or not 12 <= int(style.get('size', 18)) <= 36:
        raise ValueError('Estilo de subtítulos inválido.')
    subtitles = []
    if subtitle_mode != 'none':
        cues = job.get('cues', [])
        if not cues: raise ValueError('No hay subtítulos para incluir.')
        validate_cues(cues, duration)
        for cue in cues:
            a, b = max(float(cue['start']), start), min(float(cue['end']), end + extension)
            if a < b:
                if any(a < cut_end and b > cut_start for cut_start, cut_end in cuts):
                    raise ValueError('Un corte atraviesa un subtítulo. Ajustá sus tiempos antes de exportar.')
                shift = sum(cut_end-cut_start for cut_start, cut_end in cuts if cut_end <= a)
                subtitles.append({'start': a-start-shift, 'end': b-start-shift, 'text': cue['text']})
        if not subtitles: raise ValueError('Ningún subtítulo está dentro del recorte.')
    cards = {}
    for key in ('intro', 'outro'):
        value = job.get(key)
        if value:
            if not isinstance(value, dict): raise ValueError('Configuración de pantalla inválida.')
            text = value.get('text', '')
            try: card_duration = float(value.get('duration', 0))
            except (ValueError, TypeError): raise ValueError('Duración de pantalla inválida.') from None
            image, clip = value.get('image', ''), value.get('video', '')
            if not isinstance(image, str) or not isinstance(clip, str): raise ValueError('Ruta de pantalla inválida.')
            if not isinstance(text, str) or len(text) > 120 or '\x00' in text or not math.isfinite(card_duration) or not .5 <= card_duration <= 10:
                raise ValueError('Cada pantalla admite texto de hasta 120 caracteres y duración de imagen entre 0,5 y 10 segundos.')
            if not text.strip() and not image and not clip: raise ValueError('La pantalla necesita texto, imagen o video.')
            for color_key in ('background', 'text_background'):
                color_value = value.get(color_key, '#1b2b46' if color_key == 'background' else '')
                if not isinstance(color_value, str) or (color_value and not re.fullmatch(r'#[0-9a-fA-F]{6}', color_value)): raise ValueError('Color de pantalla inválido.')
            segments = []
            for kind, path in (('image', image), ('video', clip)):
                if not path: continue
                media_path = Path(path)
                if not media_path.is_file(): raise ValueError('No se encuentra la imagen o video de la pantalla.')
                if output.resolve() == media_path.resolve(): raise ValueError('El destino coincide con un archivo de pantalla.')
                try: info = media_info(media_path)
                except (subprocess.CalledProcessError, ValueError, OSError): raise ValueError('No se pudo leer la imagen o video de la pantalla.') from None
                if not any(stream.get('codec_type') == 'video' for stream in info.get('streams', [])): raise ValueError('El archivo de pantalla no contiene imagen o video.')
                if kind == 'video':
                    try: length = float(info['format']['duration'])
                    except (KeyError, ValueError, TypeError): raise ValueError('No se pudo determinar la duración del video de pantalla.') from None
                    if not math.isfinite(length) or length <= 0: raise ValueError('Duración de video de pantalla inválida.')
                else: length = card_duration
                segments.append({'kind': kind, 'path': str(media_path.resolve()), 'duration': length})
            cards[key] = {'text': text.strip(), 'duration': sum(x['duration'] for x in segments) if segments else card_duration, 'segments': segments, 'background': value.get('background', '#1b2b46') or '#1b2b46', 'text_background': value.get('text_background', '')}
    intro_duration = cards.get('intro', {}).get('duration', 0)
    outro_duration = cards.get('outro', {}).get('duration', 0)
    keep = []
    cursor = start
    for cut_start, cut_end in cuts:
        if cursor < cut_start: keep.append((cursor-start, cut_start-start))
        cursor = cut_end
    if cursor < end: keep.append((cursor-start, end-start))
    return {'clip_duration': end-start-removed, 'keep': keep, 'has_cuts': bool(cuts), 'duration': end-start-removed+extension, 'extension': extension, 'total_duration': end-start-removed+extension+intro_duration+outro_duration, 'intro_duration': intro_duration, 'outro_duration': outro_duration, 'cards': cards, 'delay_ms': round((offset-start-removed_before_voice+intro_duration)*1000), 'subtitles': subtitles, 'subtitle_mode': subtitle_mode, 'annotations': [(item, visible_intervals(item, start, end, cuts)) for item in annotations]}


def export(job: dict, progress: Callable[[float], None], cancelled: Callable[[], bool]) -> dict:
    """Codifica H.264/AAC en MP4, publica atómicamente y devuelve metadatos.

    Los subtítulos opcionales son seleccionables (mov_text); el original nunca
    se sobrescribe. La cancelación termina FFmpeg y descarta el temporal.
    """
    start_clock = time.monotonic(); log.info('Inicio de exportación MP4 con FFmpeg')
    source = Path(job['source']).resolve(); voice = Path(job['voice']).resolve(); output = Path(job['output']).resolve()
    plan = build_job(job, media_info(source), media_info(voice))
    music = None
    if job.get('music'):
        music = Path(job['music']).resolve()
        if not music.is_file(): raise ValueError('No se encuentra el archivo de música de fondo.')
        if output == music: raise ValueError('El destino coincide con el archivo de música.')
        try: volume = float(job.get('music_volume', 20))
        except (TypeError, ValueError): raise ValueError('Volumen de música inválido.') from None
        if not math.isfinite(volume) or not 0 <= volume <= 100: raise ValueError('El volumen de música debe estar entre 0 y 100 %.')
        try: fade = float(job.get('music_fade', 0))
        except (TypeError, ValueError): raise ValueError('Duración de fundido inválida.') from None
        if not math.isfinite(fade) or not 0 <= fade <= 10: raise ValueError('El fundido de música debe estar entre 0 y 10 segundos.')
        fade = min(fade, plan['total_duration'] / 2)
        try: music_info = media_info(music)
        except (subprocess.CalledProcessError, ValueError): raise ValueError('No se pudo leer el archivo de música.') from None
        if not any(stream.get('codec_type') == 'audio' for stream in music_info.get('streams', [])): raise ValueError('El archivo de música no contiene audio.')
    if cancelled(): raise ExportCancelled()
    fd, staging_name = tempfile.mkstemp(prefix='.programaya-export-', suffix='.mp4', dir=output.parent); os.close(fd); staging = Path(staging_name)
    proc = None
    try:
        with tempfile.TemporaryDirectory(prefix='programaya-export-') as temp:
            filters = "scale=w='trunc(iw/2)*2':h='trunc(ih/2)*2'"
            if job['resolution'] == '1080': filters = "scale=w='min(iw,1920)':h='min(ih,1080)':force_original_aspect_ratio=decrease:force_divisible_by=2"
            if not plan['has_cuts']: filters = f"trim=duration={plan['clip_duration']},setpts=PTS-STARTPTS," + filters
            command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-ss', str(job['start']), '-i', str(source), '-i', str(voice)]
            burn_filter = ''
            if plan['subtitles']:
                sub = Path(temp) / 'captions.srt'
                adjusted = plan['subtitles']
                if plan['subtitle_mode'] == 'selectable' and plan['intro_duration']:
                    adjusted = [{**cue, 'start': cue['start'] + plan['intro_duration'], 'end': cue['end'] + plan['intro_duration']} for cue in adjusted]
                sub.write_text(subtitle_text(adjusted, plan['total_duration']), encoding='utf-8')
                if plan['subtitle_mode'] == 'selectable': command += ['-i', str(sub)]
                else:
                    style = job.get('subtitle_style', {})
                    font = style.get('font', 'DejaVu Sans'); size = int(style.get('size', 18))
                    color = '&H0000FFFF' if style.get('color') == 'yellow' else '&H00FFFFFF'
                    align = 8 if style.get('position') == 'top' else 2
                    border = 3 if style.get('background') == 'box' else 1
                    burn_filter = f",subtitles=filename=captions.srt:force_style='FontName={font},FontSize={size},PrimaryColour={color},OutlineColour=&H00000000,BackColour=&H80000000,BorderStyle={border},Outline=2,Alignment={align},MarginV=18'"
            music_index = 2 + int(bool(plan['subtitles'] and plan['subtitle_mode'] == 'selectable'))
            if music: command += ['-stream_loop', '-1', '-i', str(music)]
            if plan['extension']:
                filters += f",tpad=stop_mode=clone:stop_duration={plan['extension']}"
            filters += burn_filter
            if plan['cards']:
                filters += f",tpad=start_mode=add:start_duration={plan['intro_duration']}:stop_mode=add:stop_duration={plan['outro_duration']}:color=0x1B2B46"
            for key, card in plan['cards'].items():
                condition = f"lt(t,{plan['intro_duration']})" if key == 'intro' else f"gte(t,{plan['intro_duration'] + plan['duration']})"
                filters += f",drawbox=x=0:y=0:w=iw:h=ih:color=0x{card['background'][1:]}:t=fill:enable='{condition}'"
            card_inputs = []
            next_index = music_index + int(bool(music))
            for key, card in plan['cards'].items():
                start_at = 0 if key == 'intro' else plan['intro_duration'] + plan['duration']
                for segment in card['segments']:
                    if segment['kind'] == 'image': command += ['-loop', '1', '-i', segment['path']]
                    else: command += ['-i', segment['path']]
                    card_inputs.append((next_index, start_at, segment['duration']))
                    next_index += 1; start_at += segment['duration']
            watermark = job.get('watermark')
            prefix = ''
            video_input = '[0:v]'
            if plan['has_cuts']:
                ranges = plan['keep']; count = len(ranges)
                inputs = ''.join(f'[cutin{i}]' for i in range(count))
                prefix = f'[0:v]setpts=PTS-STARTPTS,split={count}{inputs};'
                for i, (a, b) in enumerate(ranges):
                    prefix += f'[cutin{i}]trim=start={a}:end={b},setpts=PTS-STARTPTS[part{i}];'
                prefix += ''.join(f'[part{i}]' for i in range(count)) + f'concat=n={count}:v=1:a=0[cutvideo];'
                video_input = '[cutvideo]'
            graph = prefix + f'{video_input}{filters}[base0];'
            current = 'base0'
            for i, (index, start_at, length) in enumerate(card_inputs):
                graph += (f"[{index}:v]setpts=PTS-STARTPTS,trim=duration={length},setpts=PTS+{start_at}/TB[asset{i}];"
                          f"[asset{i}][{current}]scale2ref=w=main_w:h=main_h:force_original_aspect_ratio=decrease[scaledasset{i}][ref{i}];"
                          f"[scaledasset{i}]pad=width=ceil(iw/2)*2:height=ceil(ih/2)*2[assetpad{i}];"
                          f"[ref{i}][assetpad{i}]overlay=x=(W-w)/2:y=(H-h)/2:eof_action=pass:repeatlast=0:enable='gte(t,{start_at})*lt(t,{start_at + length})'[base{i+1}];")
                current = f'base{i+1}'
            for key, card in plan['cards'].items():
                if not card['text']: continue
                (Path(temp) / f'{key}.txt').write_text(textwrap.fill(card['text'], width=32), encoding='utf-8')
                condition = f"lt(t,{plan['intro_duration']})" if key == 'intro' else f"gte(t,{plan['intro_duration']+plan['duration']})"
                background = card['text_background']
                box = f"box=1:boxcolor=0x{background[1:]}:boxborderw=5:" if background else ''
                graph += f"[{current}]drawtext=textfile={key}.txt:expansion=none:fontcolor=white:fontsize='min(h/12,56)':x=(w-text_w)/2:y=(h-text_h)/2:{box}enable='{condition}'[text{key}];"
                current = f'text{key}'
            for i, (item, intervals) in enumerate(plan['annotations']):
                if not intervals: continue
                from PySide6.QtCore import QPointF, QRectF, Qt
                from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
                image = QImage(1000, 1000, QImage.Format.Format_ARGB32); image.fill(Qt.GlobalColor.transparent)
                painter = QPainter(image); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setPen(QPen(QColor(item['color']), 20)); painter.setBrush(Qt.BrushStyle.NoBrush)
                rect = QRectF(item['x'] * 10 + 10, item['y'] * 10 + 10, max(0, item['width'] * 10 - 20), max(0, item['height'] * 10 - 20))
                if item['kind'] == 'pointer':
                    painter.setPen(QPen(QColor('black'), 8)); painter.setBrush(QColor(item['color']))
                    painter.drawPolygon(QPolygonF([QPointF(rect.left(), rect.top()), QPointF(rect.left(), rect.bottom()), QPointF(rect.left() + rect.width() * .30, rect.top() + rect.height() * .73), QPointF(rect.left() + rect.width() * .49, rect.bottom()), QPointF(rect.left() + rect.width() * .63, rect.top() + rect.height() * .92), QPointF(rect.left() + rect.width() * .45, rect.top() + rect.height() * .66), QPointF(rect.right(), rect.top() + rect.height() * .64)]))
                else:
                    (painter.drawRect if item['kind'] == 'rectangle' else painter.drawEllipse)(rect)
                painter.end()
                path = Path(temp) / f'annotation-{i}.png'
                if not image.save(str(path)): raise OSError('No se pudo preparar una marca visual.')
                command += ['-loop', '1', '-i', str(path)]
                condition = '+'.join(f"(gte(t,{a + plan['intro_duration']:.6f})*lt(t,{b + plan['intro_duration']:.6f}))" for a, b in intervals)
                graph += (f"[{next_index}:v][{current}]scale2ref=w=iw:h=ih[mark{i}][markref{i}];"
                          f"[markref{i}][mark{i}]overlay=x=0:y=0:enable='{condition}'[marked{i}];")
                current = f'marked{i}'; next_index += 1
            if watermark:
                logo_index = next_index
                command += ['-loop', '1', '-i', str(Path(watermark['logo']).resolve())]
                fraction = int(watermark['size']) / 100
                opacity = int(watermark['opacity']) / 100
                position = watermark['position']
                x = '10' if position.endswith('left') else 'W-w-10'
                y = '10' if position.startswith('top') else 'H-h-10'
                graph += (f"[{logo_index}:v][{current}]scale2ref=w='min(min(main_w,iw*{fraction}),ih*0.4*mdar)':h=ow/mdar[wm][video];"
                          f"[wm]format=rgba,colorchannelmixer=aa={opacity}[alpha];"
                          f"[video][alpha]overlay=x={x}:y={y}:shortest=1[vout]")
            else:
                graph += f'[{current}]null[vout]'
            command += ['-filter_complex_threads', '1', '-filter_complex', graph, '-map', '[vout]']
            if music:
                fades = f",afade=t=in:st=0:d={fade:.6f},afade=t=out:st={plan['total_duration'] - fade:.6f}:d={fade:.6f}" if fade else ''
                audio_graph = (f"[1:a:0]asetpts=PTS-STARTPTS,adelay={plan['delay_ms']}:all=1,apad[voice];"
                               f"[{music_index}:a:0]volume={volume / 100}{fades}[music];"
                               "[voice][music]amix=inputs=2:duration=longest:normalize=0:dropout_transition=0[aout]")
                command += ['-filter_complex', audio_graph, '-map', '[aout]']
            else:
                command += ['-map', '1:a:0', '-af', f"asetpts=PTS-STARTPTS,adelay={plan['delay_ms']}:all=1,apad"]
            command += ['-t', str(plan['total_duration']), '-c:v', 'libx264', '-preset', 'medium', '-crf', str(job['crf']), '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart']
            if job.get('fps'): command += ['-r', str(job['fps'])]
            if plan['subtitles'] and plan['subtitle_mode'] == 'selectable': command += ['-map', '2:0', '-c:s', 'mov_text', '-metadata:s:s:0', 'language=spa']
            command += ['-progress', 'pipe:1', '-nostats', str(staging)]
            with tempfile.TemporaryFile(mode='w+t') as errors:
                proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors, text=True, bufsize=1, cwd=temp, env=system_environment())
                assert proc.stdout is not None
                for line in proc.stdout:
                    if cancelled(): proc.terminate(); break
                    if line.startswith('out_time_us='):
                        try: progress(min(99.0, max(0.0, int(line.split('=', 1)[1]) / 1e6 / plan['total_duration'] * 100)))
                        except ValueError: pass
                proc.stdout.close()
                code = proc.wait()
                if cancelled(): raise ExportCancelled()
                if code != 0:
                    errors.seek(0); detail = errors.read()[-1500:]
                    raise RuntimeError('FFmpeg no pudo exportar el video. ' + detail)
            info = media_info(staging); streams = info.get('streams', [])
            if not any(x.get('codec_type') == 'video' for x in streams) or not any(x.get('codec_type') == 'audio' for x in streams): raise RuntimeError('El archivo generado no contiene las pistas esperadas.')
            actual = float(info['format']['duration'])
            if abs(actual - plan['total_duration']) > max(.25, plan['total_duration'] * .02): raise RuntimeError('La duración del archivo generado no coincide con el recorte.')
            if cancelled(): raise ExportCancelled()
            os.link(staging, output)
            video_stream = next(x for x in streams if x.get('codec_type') == 'video')
            progress(100)
            log.info('Exportación MP4 finalizada en %.2f s', time.monotonic() - start_clock)
            return {'path': str(output.resolve()), 'duration': actual, 'size': output.stat().st_size, 'width': video_stream.get('width'), 'height': video_stream.get('height'), 'elapsed': time.monotonic()-start_clock}
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=3)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        staging.unlink(missing_ok=True)
