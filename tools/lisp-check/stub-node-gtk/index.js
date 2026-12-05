// Stand-in for node-gtk: lisp-check runs velisp with --no-dcl, so GTK (DCL dialogs) is never loaded.
module.exports = { require() { throw new Error("DCL dialogs are not available in lisp-check") }, startLoop() {} };
