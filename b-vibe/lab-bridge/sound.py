"""Route the original single and paired scores. The street reuses its master AAC."""
def mix(page, i, key, dur):
    if i == 6:
        from duo import mix as compose
    else:
        from music import mix as compose
    compose(page, i, key, dur)


def finish(*args):
    from render import batch
    return batch.finish(*args)
