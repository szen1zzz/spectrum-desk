{ pkgs ? import <nixpkgs> {} }:
pkgs.python3Packages.buildPythonApplication {
  pname = "spectrum-desk";
  version = "0.1.0";
  pyproject = true;
  src = pkgs.lib.cleanSource ./.;
  build-system = [ pkgs.python3Packages.setuptools ];
  dependencies = with pkgs.python3Packages; [ numpy pyzmq ];
  nativeBuildInputs = [ pkgs.makeWrapper ];
  doCheck = true;
  checkPhase = "python -m unittest discover -s tests -v";
  postFixup = ''wrapProgram "$out/bin/spectrum-desk" --prefix PATH : "${pkgs.lib.makeBinPath [ pkgs.pulseaudio pkgs.ffmpeg-full pkgs.rxvt-unicode ]}"'';
  meta = { license = pkgs.lib.licenses.mit; platforms = pkgs.lib.platforms.linux; mainProgram = "spectrum-desk"; };
}
