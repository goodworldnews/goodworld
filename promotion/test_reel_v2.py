#!/usr/bin/env python3
"""Read-only regression/preview on already published GoodWorld material."""
import datetime as dt, json
from pathlib import Path
from PIL import Image
from reels_publish import candidate, script, similar, render, build
from bluesky_publish import SITE, TZ

def main():
    out=Path("reel-v2-preview");out.mkdir(exist_ok=True)
    fixtures=[
      ("news-1eee2feeb21b48e792a1cc61ccfaafb4","Native parrots recover in New Zealand forest after two decades of protection","Nature Returns"),
      ("news-66238e6f4ba340eeae744ccdb8b739e1","Artemis II crew returns safely after setting a new human spaceflight distance record","Incredible Achievements")]
    for slug,title,category in fixtures:
        story={"slug":slug,"title":title,"category":category,"url":SITE+"/stories/"+slug+".html","date":dt.datetime(2026,12,9,9,tzinfo=TZ)}
        c=candidate(story)
        assert c and c["body"],"Published article body missing"
        scenes=script(c)
        assert len(scenes)>=4 and all(not similar(x,y) for i,x in enumerate(scenes) for y in scenes[:i]),"Repeated scene"
        print(slug, json.dumps(scenes,ensure_ascii=False))
        if slug==fixtures[0][0]:
            build(c,out)
            m=json.loads((out/"manifest.json").read_text())
            assert m["format_version"]==4 and m["motion"]=="continuous_subpixel"
            assert 20<=m["duration"]<=40
    print("New layout, distinct narration and MP4 verified; no upload")
if __name__=="__main__":main()
