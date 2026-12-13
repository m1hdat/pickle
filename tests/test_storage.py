from scripts.common import read_json, write_json


def test_atomic_checkpoint_retries_transient_windows_lock(tmp_path, monkeypatch):
    import scripts.common as module
    original_replace = module.os.replace
    calls = []

    def locked_once(source, destination):
        calls.append(1)
        if len(calls) == 1:
            raise PermissionError('temporary reader lock')
        return original_replace(source, destination)

    monkeypatch.setattr(module.os, 'replace', locked_once)
    monkeypatch.setattr(module.time, 'sleep', lambda _: None)
    target = tmp_path / 'checkpoint.json'
    write_json(target, {'name': 'Vợt kiểm thử'})
    assert len(calls) == 2
    assert read_json(target) == {'name': 'Vợt kiểm thử'}
    assert not target.with_suffix('.json.tmp').exists()
