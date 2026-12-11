# 发布上传增加直连兜底（代理 16KB/s/408 不再阻塞发版）
PyGithub/gh 上传失败时用 curl --noproxy 直连 uploads.github.com；token 走 --config - 不进 argv；实测 43MB/38s、84MB/47s
@verify tests.test_rev25_publish_fallback（4 例：成功/尺寸不符/无 token/curl 失败）
