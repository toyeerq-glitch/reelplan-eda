// Test only. Route registrations to an isolated namespace in the disposable
// CLI session. All lookups and invocations still go through the actual editor.
// In particular no return value for the exerciser, DRC or API is stubbed.
function inPreview(host) {
  const overrides = {
    sys_MessageBus: {
      rpcService: (key, fn) => host.sys_MessageBus.rpcService('preview.' + key, fn),
    },
    sys_Help: { help: (area, ns, key) => host.sys_Help.help(area, 'preview' + ns, key) },
    sys_ExternalApi: {
      register: (ns, ...args) => host.sys_ExternalApi.register('preview' + ns, ...args),
    },
  };
  return new Proxy(
    {},
    {
      get: (_, key) =>
        Object.prototype.hasOwnProperty.call(overrides, key) ? overrides[key] : host[key],
    }
  );
}
