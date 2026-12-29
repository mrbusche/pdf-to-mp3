import argparse
import asyncio
import os
import tempfile
import textwrap
from pathlib import Path

import edge_tts
import pymupdf
from edge_tts.exceptions import ConnectionClosedBeforeAudio, IncompleteAudio


async def synthesize_chunk(text):
    for attempt in range(3):
        try:
            audio = bytearray()
            communicate = edge_tts.Communicate(text, 'en-US-AriaNeural')
            async for message in communicate.stream():
                if message['type'] == 'audio':
                    audio.extend(message['data'])
            return audio
        except (ConnectionClosedBeforeAudio, IncompleteAudio):
            if attempt == 2:
                raise
            await asyncio.sleep(2 ** (attempt + 1))


async def main(filename):
    with pymupdf.open(filename) as doc:
        # Stop at page 10 to skip the References and Appendix visualizations
        text = '\n'.join(doc[i].get_text() for i in range(min(10, len(doc))))

    chunks = [
        chunk
        for chunk in textwrap.wrap(text, width=1200, replace_whitespace=False, drop_whitespace=False)
        if chunk.strip()
    ]
    if not chunks:
        raise ValueError('The PDF contains no extractable text.')

    output = Path(Path(filename).stem + '.mp3')
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, suffix='.mp3', delete=False) as temp:
            temporary_path = Path(temp.name)
            for index, chunk in enumerate(chunks, 1):
                print(f'Converting part {index}/{len(chunks)}...', flush=True)
                temp.write(await synthesize_chunk(chunk))
        os.replace(temporary_path, output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def cli():
    parser = argparse.ArgumentParser(description='Convert a PDF to speech.')
    parser.add_argument('filename', help='Path to the PDF file')
    args = parser.parse_args()
    asyncio.run(main(args.filename))
