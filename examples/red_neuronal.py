"""python examples/red_neuronal.py  ->  red_neuronal.mp4"""

from colabgram import Video

v = Video(theme="aurora")
v.title("¿Qué es una red neuronal?", subtitle="Una función que aprende de ejemplos")
v.bullets("Entradas: números", "Pesos: lo que se aprende", "Salida: una predicción")
v.equation(r"y = \sigma(Wx + b)", caption="Una neurona: suma ponderada + activación").highlight("W")
v.plot("1 / (1 + exp(-x))", range=(-6, 6), label=r"\sigma(x)")
v.text("Apilando muchas neuronas aparecen patrones complejos.", size="large")
v.render("red_neuronal.mp4", quality="medium")
