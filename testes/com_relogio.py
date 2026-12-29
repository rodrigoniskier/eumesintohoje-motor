"""Executa a etapa de publicação fingindo que agora é outra hora. Uso: com_relogio.py SEGUNDOS ação"""
import datetime as dt, os, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R + "/motor"); t = float(sys.argv[1])
import cofre, etapa_publicar as ep
ep.agora = lambda: dt.datetime.fromtimestamp(t, ep.FUSO); abrir = cofre.abrir; cofre.abrir = lambda a, b: abrir(a, b, t); sys.argv = ["x", sys.argv[2]]; ep.main()
