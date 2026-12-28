"""A JSON Schema for one JSONL record. No generated component enters startup."""


def schema(tags, legacy):
    text = {"type": "string"}
    integer = {"type": "integer", "minimum": 0}
    null = {"type": "null"}
    number = {"type": "number"}

    def optional(spec):
        return {"anyOf": [spec, null]}

    def obj(**kw):
        return dict(type="object", required=list(kw), properties=kw, additionalProperties=False)

    def seq(spec, length=None):
        return dict(type="array", items=spec, **({} if length is None else dict(minItems=length,maxItems=length)))

    def code(name):
        return {"enum":[*tags[name],None], "description":str(tags[name])}

    def old(name):
        return optional(obj(**{k: optional(seq(text) if k == "lab_dominant_hex" else number)
                               for k in legacy[name]}))

    unit = dict(type="number", minimum=0, maximum=1)
    changes = seq(obj(mid_ms=integer,lag_ms=optional(dict(type="integer"))))
    opening = obj(sample_hz={"enum":[5,6]},pairs=integer,median16=unit,median32=unit,
                  audio_ms=integer,attacks=integer,changes=changes)
    fav = obj(sheet=text, url=text, subject=text, viewport=seq(integer,4), box=seq(integer,4),
              fraction=unit,observation=text,look=text,hypothesis=seq(text,3))
    root = obj(key={"type":"string","pattern":"^(bili|dy|xhs):[a-zA-Z0-9]+$"},
               title=text,v3={"type":"boolean"},source_sha256=optional({"type":"string","pattern":"^[0-9a-f]{64}$"}),
               atlas=optional(integer),favorite=optional(fav),filmstrip=optional(seq(text,2)),
               argument=obj(code=code("argument"),cue=text,legacy=optional(text)),
               composition=obj(code=code("space"),legacy=old("composition"),
                               view=optional(text),overlay=optional(text)),
               dynamics=obj(code=code("driver"),legacy=old("dynamics"),opening=optional(opening),
                            transition=optional(text),sfx=optional(text)),
               surface=obj(legacy=old("surface"),material=text,medium=optional(text)),
               blind=optional(obj(no_title=text,muted=text,with_sound=text,reviewer=text)))
    root["$schema"]="https://json-schema.org/draft/2020-12/schema"
    root["title"]="ai-video v4 单作品研究记录"
    root["if"]={"properties":{"v3":{"const":False}}}
    root["then"]={"properties":{"favorite":fav,"source_sha256":null,"atlas":null,
                                "dynamics":{"properties":{"code":null,"opening":null}}}}
    root["else"]={"properties":{"source_sha256":text,"dynamics":{"properties":{"opening":opening}}}}
    return root
