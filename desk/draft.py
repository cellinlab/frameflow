import json
from uuid import uuid4


def save_identity(project, name):
    content, meta = project / "draft_content.json", project / "draft_meta_info.json"
    data, fields = (json.loads(p.read_text(encoding="utf8")) for p in (content, meta))
    # The generator ships constant sample IDs. Only write freshly created drafts.
    data["id"] = str(uuid4()).upper()
    fields.update(
        draft_id=str(uuid4()).upper(),
        draft_name=name,
        tm_duration=data["duration"],
        draft_fold_path=str(project),
        draft_root_path=str(project.parent),
    )
    for file, doc in ((content, data), (meta, fields)):
        file.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf8")
