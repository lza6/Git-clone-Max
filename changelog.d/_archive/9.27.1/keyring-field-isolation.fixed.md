# keyring 后端凭据按字段隔离，消除跨字段/跨主机串台
原实现所有加密字段共用 github_token 单槽，proxy 在最后写入 → token/host_tokens/webhook/IM 全被解成代理串；现按字段名分槽，token 沿用旧槽兼容历史
@verify tests.test_rev25_db_hardening::TestKeyringFieldIsolation（全字段往返 + 旧槽兼容）
