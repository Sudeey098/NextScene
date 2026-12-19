"""Catalog and top-5 highest-rated film lookup for 10 prominent actors using ratings.csv."""

from __future__ import annotations

import os
from typing import Optional

import pandas as pd

try:
    from src.movie_ratings import load_dataset_ratings_stats, normalize_display_title
    from src.tmdb_client import fetch_movie_details
except ImportError:
    from movie_ratings import load_dataset_ratings_stats, normalize_display_title
    from tmdb_client import fetch_movie_details


# Curated local metadata (plot summaries & cast) for movies in the 10-actor catalog.
# Keys are MovieLens movieId values verified against data/movies_processed.pkl & data/ratings.csv.
MOVIE_METADATA: dict[int, dict] = {
    # --- Leonardo DiCaprio ---
    48516: {
        "overview": "Boston'da gizli bir polis memuru İrlanda mafyasına sızarken, mafyanın bir köstebeği de polis teşkilatına yerleşir; iki taraf birbirinin kimliğini ortaya çıkarmak için zamana karşı yarışır.",
        "cast": ["Leonardo DiCaprio", "Matt Damon", "Jack Nicholson", "Mark Wahlberg", "Martin Sheen"],
    },
    79132: {
        "overview": "İnsanların rüyalarına girerek bilinçaltından sırlar çalan yetenekli bir hırsıza, bu kez bir CEO'nun zihnine yeni bir fikir yerleştirme görevi verilir.",
        "cast": ["Leonardo DiCaprio", "Joseph Gordon-Levitt", "Elliot Page", "Tom Hardy", "Ken Watanabe"],
    },
    74458: {
        "overview": "1954 yılında ABD mareşali Teddy Daniels, akıl hastası suçluların tutulduğu uzak bir adadaki hastaneden kaybolan bir hastayı araştırırken kendi gerçekliğini sorgulamaya başlar.",
        "cast": ["Leonardo DiCaprio", "Mark Ruffalo", "Ben Kingsley", "Michelle Williams", "Emily Mortimer"],
    },
    99114: {
        "overview": "İç Savaş öncesi Amerika'da özgürlüğüne kavuşan bir köle olan Django, Alman bir ödül avcısının yardımıyla karısını acımasız bir plantasyon sahibinin elinden kurtarmaya çalışır.",
        "cast": ["Jamie Foxx", "Christoph Waltz", "Leonardo DiCaprio", "Kerry Washington", "Samuel L. Jackson"],
    },
    5989: {
        "overview": "Genç bir dolandırıcı olan Frank Abagnale Jr., pilot, doktor ve savcı kılığına girerek milyonlarca dolarlık sahte çek bozdururken kararlı bir FBI ajanı peşine düşer.",
        "cast": ["Leonardo DiCaprio", "Tom Hanks", "Christopher Walken", "Martin Sheen", "Amy Adams"],
    },
    106782: {
        "overview": "Wall Street borsacısı Jordan Belfort'un 1990'larda kurduğu aracı kurumla elde ettiği baş döndürücü yükseliş, aşırılıklar ve federal soruşturmayla gelen çöküş hikayesi.",
        "cast": ["Leonardo DiCaprio", "Jonah Hill", "Margot Robbie", "Matthew McConaughey", "Kyle Chandler"],
    },
    139385: {
        "overview": "1820'lerin vahşi sınır topraklarında ayı saldırısında ağır yaralanıp ekibi tarafından ölüme terk edilen kürk avcısı Hugh Glass, hayatta kalmak ve intikam almak için zorlu bir yolculuğa çıkar.",
        "cast": ["Leonardo DiCaprio", "Tom Hardy", "Domhnall Gleeson", "Will Poulter", "Forrest Goodluck"],
    },
    49530: {
        "overview": "1990'ların Sierra Leone iç savaşında bir balıkçı, bir elmas kaçakçısı ve bir gazetecinin yolları, hayatlarını değiştirebilecek nadir bir pembe elmasın peşinde kesişir.",
        "cast": ["Leonardo DiCaprio", "Djimon Hounsou", "Jennifer Connelly", "Kagiso Kuypers", "Arnold Vosloo"],
    },
    1721: {
        "overview": "Farklı sosyal sınıflardan gelen genç bir sanatçı ile nişanlı bir aristokrat, talihsiz ilk seferine çıkan RMS Titanic gemisinde tutkulu bir aşk yaşar.",
        "cast": ["Leonardo DiCaprio", "Kate Winslet", "Billy Zane", "Kathy Bates", "Bill Paxton"],
    },
    # --- Tom Hanks ---
    356: {
        "overview": "Saf kalpli ve iyimser Forrest Gump, çocukluk aşkı Jenny'yi unutamadan 20. yüzyıl Amerikan tarihinin en önemli olaylarının tam ortasında yer alır.",
        "cast": ["Tom Hanks", "Robin Wright", "Gary Sinise", "Mykelti Williamson", "Sally Field"],
    },
    3147: {
        "overview": "1930'larda bir idam koğuşu gardiyanı, iki küçük kızı öldürmekle suçlanan dev yapılı mahkum John Coffey'nin mucizevi iyileştirme güçlerine sahip olduğunu keşfeder.",
        "cast": ["Tom Hanks", "Michael Clarke Duncan", "David Morse", "Bonnie Hunt", "Sam Rockwell"],
    },
    2028: {
        "overview": "Normandiya Çıkarması'nın ardından Yüzbaşı John Miller ve mangası, üç kardeşi savaşta hayatını kaybeden Er James Ryan'ı düşman hatlarının gerisinden sağ salim eve getirmekle görevlendirilir.",
        "cast": ["Tom Hanks", "Matt Damon", "Tom Sizemore", "Edward Burns", "Barry Pepper"],
    },
    78499: {
        "overview": "Andy üniversiteye gitmeye hazırlanırken Woody, Buzz ve diğer oyuncaklar yanlışlıkla bir kreşe bırakılır; eve dönebilmek için birlikte cesur bir kaçış planı yaparlar.",
        "cast": ["Tom Hanks", "Tim Allen", "Joan Cusack", "Ned Beatty", "Don Rickles"],
    },
    105504: {
        "overview": "2009 yılında ABD bandıralı MV Maersk Alabama kargo gemisi Somalili korsanlar tarafından kaçırıldığında, Kaptan Richard Phillips mürettebatını korumak için büyük bir gerilimin ortasında kalır.",
        "cast": ["Tom Hanks", "Barkhad Abdi", "Catherine Keener", "Barkhad Abdirahman", "Faysal Ahmed"],
    },
    1: {
        "overview": "Küçük Andy'nin en sevdiği kovboy oyuncağı Woody, doğum gününde gelen uzay korucusu Buzz Lightyear'ı kıskanır; ancak ikili tehlikeye düştüklerinde dostluğu keşfederler.",
        "cast": ["Tom Hanks", "Tim Allen", "Don Rickles", "Jim Varney", "Wallace Shawn"],
    },
    150: {
        "overview": "1970'teki Apollo 13 Ay görevinde meydana gelen oksijen tankı patlamasının ardından üç astronot ve yer kontrol ekibi, uzay aracını Dünya'ya güvenle döndürmek için amansız bir mücadele verir.",
        "cast": ["Tom Hanks", "Bill Paxton", "Kevin Bacon", "Gary Sinise", "Ed Harris"],
    },
    4022: {
        "overview": "Bir uçak kazasından sağ kurtulan FedEx sistem analisti Chuck Noland, ıssız bir Pasifik adasında yıllarca tek başına hayatta kalmaya çalışır.",
        "cast": ["Tom Hanks", "Helen Hunt", "Nick Searcy", "Chris Noth", "Lari White"],
    },
    # --- Robert De Niro ---
    1221: {
        "overview": "Genç Vito Corleone'nin 1920'lerin New York'undaki yükselişi ile oğlu Michael'ın 1950'lerde aile imparatorluğunu genişletirken yaşadığı yalnızlaşma paralel olarak anlatılır.",
        "cast": ["Al Pacino", "Robert De Niro", "Robert Duvall", "Diane Keaton", "John Cazale"],
    },
    1213: {
        "overview": "Genç yaşta gangster dünyasına adım atan Henry Hill'in, Jimmy Conway ve Tommy DeVito ile birlikte Amerikan mafyası içindeki yükselişi ve düşüşü anlatılır.",
        "cast": ["Robert De Niro", "Ray Liotta", "Joe Pesci", "Lorraine Bracco", "Paul Sorvino"],
    },
    1228: {
        "overview": "Orta sıklet boks şampiyonu Jake LaMotta'nın ringdeki amansız hırsı, kıskançlığı ve öfkesiyle özel hayatını nasıl yıkıma sürüklediğinin çarpıcı biyografisi.",
        "cast": ["Robert De Niro", "Cathy Moriarty", "Joe Pesci", "Frank Vincent", "Nicholas Colasanto"],
    },
    111: {
        "overview": "Vietnam Savaşı sonrası uykusuzluk çeken yalnız taksi şoförü Travis Bickle, New York sokaklarındaki yozlaşmaya karşı giderek tehlikeli bir saplantı geliştirir.",
        "cast": ["Robert De Niro", "Jodie Foster", "Cybill Shepherd", "Harvey Keitel", "Peter Boyle"],
    },
    1227: {
        "overview": "New York'un yoksul Yahudi mahallesinde büyüyen bir grup arkadaşın İçki Yasağı döneminde güçlü gangsterlere dönüşümü, dostluk ve ihanet ekseninde yıllara yayılır.",
        "cast": ["Robert De Niro", "James Woods", "Elizabeth McGovern", "Treat Williams", "Joe Pesci"],
    },
    6: {
        "overview": "Los Angeles'ın en zeki soyguncusu Neil McCauley ile onu yakalamaya kararlı dedektif Vincent Hanna arasında profesyonel saygıyla örülü büyük bir kedi-fare oyunu başlar.",
        "cast": ["Al Pacino", "Robert De Niro", "Val Kilmer", "Jon Voight", "Tom Sizemore"],
    },
    16: {
        "overview": "1970'lerin Las Vegas'ında mafya adına dev bir kumarhaneyi yöneten Sam 'Ace' Rothstein, açgözlülük, ihanet ve yakın arkadaşı Nicky'nin şiddet eğilimi yüzünden her şeyini kaybetme tehlikesi yaşar.",
        "cast": ["Robert De Niro", "Sharon Stone", "Joe Pesci", "James Woods", "Don Rickles"],
    },
    1263: {
        "overview": "Pensilvanya'nın küçük bir sanayi kasabasından üç yakın arkadaşın hayatı, Vietnam Savaşı'nda yaşadıkları travmatik deneyimlerle geri dönülmez biçimde değişir.",
        "cast": ["Robert De Niro", "Christopher Walken", "John Cazale", "John Savage", "Meryl Streep"],
    },
    # --- Brad Pitt ---
    2959: {
        "overview": "Uykusuzluk ve modern tüketim hayatından bunalan bir beyaz yakalı, karizmatik sabun satıcısı Tyler Durden ile tanışarak gizli bir dövüş kulübü kurar.",
        "cast": ["Brad Pitt", "Edward Norton", "Helena Bonham Carter", "Meat Loaf", "Jared Leto"],
    },
    4011: {
        "overview": "Londra'nın yeraltı dünyasında çalınan dev bir elmasın peşindeki suçlular, boks organizatörleri ve kaotik karakterlerin yolları absürt bir zincirleme olayla kesişir.",
        "cast": ["Jason Statham", "Brad Pitt", "Benicio del Toro", "Dennis Farina", "Vinnie Jones"],
    },
    68157: {
        "overview": "Nazi işgali altındaki Fransa'da bir grup Yahudi-Amerikan asker ile ailesini kaybeden genç bir sinema salonu sahibi, Nazi liderlerine karşı suikast planları yapar.",
        "cast": ["Brad Pitt", "Christoph Waltz", "Mélanie Laurent", "Eli Roth", "Michael Fassbender"],
    },
    32: {
        "overview": "Ölümcül bir virüsün insanlığı yeraltına hapsettiği 2035 yılından bir mahkum, salgının kaynağını bulmak üzere 1990'lara zaman yolculuğuna gönderilir.",
        "cast": ["Bruce Willis", "Madeleine Stowe", "Brad Pitt", "Christopher Plummer", "David Morse"],
    },
    47: {
        "overview": "Emekliliğine günler kalan deneyimli bir dedektif ile genç ortağı, yedi ölümcül günahı temel alarak cinayetler işleyen acımasız bir seri katilin izini sürer.",
        "cast": ["Brad Pitt", "Morgan Freeman", "Gwyneth Paltrow", "Kevin Spacey", "R. Lee Ermey"],
    },
    148626: {
        "overview": "2008 küresel finans krizi öncesinde ABD konut piyasasındaki çöküşü öngören bir grup dışlanmış yatırımcı, Wall Street bankalarına karşı büyük bir bahis oynar.",
        "cast": ["Christian Bale", "Steve Carell", "Ryan Gosling", "Brad Pitt", "Jeremy Strong"],
    },
    89492: {
        "overview": "Kısıtlı bütçeli Oakland A's beyzbol takımının genel menajeri Billy Beane, istatistiksel veri analizi kullanarak rekabetçi bir kadro kurmaya çalışır.",
        "cast": ["Brad Pitt", "Jonah Hill", "Philip Seymour Hoffman", "Robin Wright", "Chris Pratt"],
    },
    4963: {
        "overview": "Hapisten yeni çıkan karizmatik dolandırıcı Danny Ocean, Las Vegas'ın en büyük üç kumarhanesini aynı gecede soymak için on bir kişilik uzman bir ekip toplar.",
        "cast": ["George Clooney", "Brad Pitt", "Matt Damon", "Julia Roberts", "Andy Garcia"],
    },
    # --- Morgan Freeman ---
    318: {
        "overview": "İşlemediği bir cinayet yüzünden ömür boyu hapis cezasına çarptırılan bankacı Andy Dufresne, Shawshank Hapishanesi'nde Red ile derin bir dostluk kurar ve umudunu hiç kaybetmez.",
        "cast": ["Tim Robbins", "Morgan Freeman", "Bob Gunton", "William Sadler", "Clancy Brown"],
    },
    58559: {
        "overview": "Batman, Teğmen Gordon ve Savcı Harvey Dent Gotham'daki suç örgütlerini çökertmeye çalışırken, şehri kaosa sürükleyen anarşist Joker ile karşı karşıya kalırlar.",
        "cast": ["Christian Bale", "Heath Ledger", "Aaron Eckhart", "Michael Caine", "Morgan Freeman"],
    },
    1242: {
        "overview": "Amerikan İç Savaşı'nda kurulan ilk tamamen siyah gönüllülerden oluşan 54. Massachusetts Piyade Alayı'nın önyargılara ve cepheye karşı verdiği onurlu mücadele.",
        "cast": ["Matthew Broderick", "Denzel Washington", "Cary Elwes", "Morgan Freeman", "Andre Braugher"],
    },
    1266: {
        "overview": "Eski kanun kaçağı William Munny, ailesini geçindirmek için son bir ödül avı görevi üstlenir ve eski ortağı Ned Logan ile zorlu bir hesaplaşmaya gider.",
        "cast": ["Clint Eastwood", "Gene Hackman", "Morgan Freeman", "Richard Harris", "Jaimz Woolvett"],
    },
    33794: {
        "overview": "Ailesinin öldürülmesinin ardından dünyayı dolaşıp dövüş ve disiplin eğitimi alan Bruce Wayne, yozlaşmış Gotham şehrini kurtarmak için Batman kimliğini yaratır.",
        "cast": ["Christian Bale", "Michael Caine", "Liam Neeson", "Katie Holmes", "Morgan Freeman"],
    },
    30707: {
        "overview": "Kariyerinin sonundaki huysuz boks antrenörü Frankie Dunn, azimli kadın boksör Maggie Fitzgerald'ı çalıştırmayı kabul edince ikisi arasında güçlü bir bağ doğar.",
        "cast": ["Clint Eastwood", "Hilary Swank", "Morgan Freeman", "Jay Baruchel", "Mike Colter"],
    },
    1962: {
        "overview": "1948 Atlanta'sında inatçı ve yaşlı bir kadın ile sabırlı siyah şoförü Hoke arasında yirmi beş yıla yayılan samimi ve dönüştürücü bir dostluk gelişir.",
        "cast": ["Morgan Freeman", "Jessica Tandy", "Dan Aykroyd", "Patti LuPone", "Esther Rolle"],
    },
    # --- Al Pacino ---
    858: {
        "overview": "New York'un güçlü mafya ailesi Corleone'lerin lideri Don Vito'nun imparatorluğu, aile işlerinden uzak durmak isteyen en küçük oğlu Michael'a geçmek üzeredir.",
        "cast": ["Marlon Brando", "Al Pacino", "James Caan", "Robert Duvall", "Diane Keaton"],
    },
    3362: {
        "overview": "Sıcak bir Brooklyn öğleden sonrasında amatör bir banka soygunu ters gidince rehineler, medya ve polis kuşatması altında gerilim dolu saatler yaşanır.",
        "cast": ["Al Pacino", "John Cazale", "Charles Durning", "Chris Sarandon", "James Broderick"],
    },
    4262: {
        "overview": "1980'lerde Miami'ye gelen Kübalı mülteci Tony Montana, acımasız hırsıyla şehrin en büyük uyuşturucu baronlarından birine dönüşür ancak paranoyası sonunu hazırlar.",
        "cast": ["Al Pacino", "Michelle Pfeiffer", "Steven Bauer", "Mary Elizabeth Mastrantonio", "Robert Loggia"],
    },
    3735: {
        "overview": "Dürüst New York polisi Frank Serpico, teşkilat içindeki yaygın rüşvet çarkına boyun eğmeyi reddeder ve kendi meslektaşlarına karşı tek başına savaş açar.",
        "cast": ["Al Pacino", "John Randolph", "Jack Kehoe", "Biff McGuire", "Tony Roberts"],
    },
    1466: {
        "overview": "Gizli görevdeki FBI ajanı Joe Pistone, yaşlanan mafya üyesi Lefty Ruggiero'nun güvenini kazanarak New York mafyasına sızar ancak rolü ile kimliği arasındaki çizgi bulanıklaşır.",
        "cast": ["Al Pacino", "Johnny Depp", "Michael Madsen", "Bruno Kirby", "Anne Heche"],
    },
    431: {
        "overview": "Hapisten çıkan eski suç lideri Carlito Brigante, geçmişini geride bırakıp temiz bir hayat kurmak istese de eski çevresi onu yeniden karanlığa çeker.",
        "cast": ["Al Pacino", "Sean Penn", "Penelope Ann Miller", "John Leguizamo", "Luis Guzmán"],
    },
    # --- Christian Bale ---
    54997: {
        "overview": "Maddi sıkıntı içindeki çiftçi Dan Evans, tehlikeli haydut Ben Wade'i adalete teslim edilecek trene kadar götürme görevini üstlenirken ikili arasında gerilimli bir saygı gelişir.",
        "cast": ["Russell Crowe", "Christian Bale", "Ben Foster", "Logan Lerman", "Peter Fonda"],
    },
    48780: {
        "overview": "19. yüzyıl Londra'sında iki eski dost sihirbaz, trajik bir kazanın ardından kusursuz sahne illüzyonunu yaratmak uğruna yıkıcı bir rekabete sürüklenir.",
        "cast": ["Hugh Jackman", "Christian Bale", "Scarlett Johansson", "Michael Caine", "Rebecca Hall"],
    },
    91529: {
        "overview": "Sekiz yıl boyunca ortadan kaybolan Batman, acımasız paralı asker Bane'in Gotham şehrini kuşatmasıyla hem fiziksel hem de zihinsel en büyük sınavına çıkar.",
        "cast": ["Christian Bale", "Tom Hardy", "Anne Hathaway", "Gary Oldman", "Joseph Gordon-Levitt"],
    },
    8950: {
        "overview": "Bir yıldır hiç uyuyamayan ve giderek zayıflayan fabrika işçisi Trevor Reznik, yaşadığı gizemli olayların ardından kendi zihnindeki karanlık bir sırrın peşine düşer.",
        "cast": ["Christian Bale", "Jennifer Jason Leigh", "Aitana Sánchez-Gijón", "John Sharian", "Michael Ironside"],
    },
    4103: {
        "overview": "İkinci Dünya Savaşı sırasında Şanghay'da ailesinden ayrı düşen genç İngiliz çocuk Jim, Japon esir kampında hayatta kalmayı ve büyümeyi öğrenir.",
        "cast": ["Christian Bale", "John Malkovich", "Miranda Richardson", "Nigel Havers", "Joe Pantoliano"],
    },
    3535: {
        "overview": "1980'lerin New York'unda dışarıdan kusursuz görünen zengin yatırım bankacısı Patrick Bateman, geceleri karanlık ve rahatsız edici bir çifte hayat sürer.",
        "cast": ["Christian Bale", "Willem Dafoe", "Jared Leto", "Josh Lucas", "Reese Witherspoon"],
    },
    # --- Johnny Depp ---
    1884: {
        "overview": "Eksantrik gazeteci Raoul Duke ve avukatı Dr. Gonzo, bir motosiklet yarışını haber yapmak üzere Las Vegas'a doğru çılgın ve halüsinatif bir yolculuğa çıkar.",
        "cast": ["Johnny Depp", "Benicio del Toro", "Tobey Maguire", "Christina Ricci", "Ellen Barkin"],
    },
    6539: {
        "overview": "Kurnaz korsan Kaptan Jack Sparrow ve genç demirci Will Turner, lanetli mürettebat tarafından kaçırılan Elizabeth Swann'ı kurtarmak için Karayipler'e açılır.",
        "cast": ["Johnny Depp", "Geoffrey Rush", "Orlando Bloom", "Keira Knightley", "Jack Davenport"],
    },
    337: {
        "overview": "Küçük bir Iowa kasabasında yaşayan Gilbert Grape, annesi ve zihinsel engelli küçük kardeşi Arnie'ye bakarken kendi hayalleri ile sorumlulukları arasında sıkışır.",
        "cast": ["Johnny Depp", "Leonardo DiCaprio", "Juliette Lewis", "Mary Steenburgen", "Darlene Cates"],
    },
    56757: {
        "overview": "Haksız yere sürgüne gönderilen berber Benjamin Barker, Sweeney Todd adıyla Londra'ya dönerek ailesini elinden alan yargıçtan kanlı bir intikam almaya yemin eder.",
        "cast": ["Johnny Depp", "Helena Bonham Carter", "Alan Rickman", "Timothy Spall", "Sacha Baron Cohen"],
    },
    2291: {
        "overview": "Mucidi tarafından yarım bırakıldığı için ellerinin yerinde makaslar bulunan nazik yapay insan Edward, banliyö hayatına ve genç Kim'e alışmaya çalışır.",
        "cast": ["Johnny Depp", "Winona Ryder", "Dianne Wiest", "Anthony Michael Hall", "Alan Arkin"],
    },
    235: {
        "overview": "Hollywood tarihinin en tuhaf düşük bütçeli yönetmenlerinden Ed Wood'un, sınırsız tutkusu ve alışılmadık ekibiyle film çekme mücadelesini anlatan sıcak bir biyografi.",
        "cast": ["Johnny Depp", "Martin Landau", "Sarah Jessica Parker", "Patricia Arquette", "Bill Murray"],
    },
    8970: {
        "overview": "İskoç oyun yazarı J. M. Barrie, dul bir anne ve dört çocuğuyla kurduğu dostluktan ilham alarak ölümsüz eseri Peter Pan'ı kaleme alır.",
        "cast": ["Johnny Depp", "Kate Winslet", "Julie Christie", "Radha Mitchell", "Dustin Hoffman"],
    },
    # --- Meryl Streep ---
    1244: {
        "overview": "New York'ta yaşayan orta yaşlı televizyon yazarı Isaac, aşk, sanat ve sadakat karmaşası içinde kendi ilişkilerini ve dostluklarını sorgular.",
        "cast": ["Woody Allen", "Diane Keaton", "Michael Murphy", "Mariel Hemingway", "Meryl Streep"],
    },
    72226: {
        "overview": "Eski alışkanlıklarına dayanamayan zeki Bay Tilki, üç huysuz çiftçinin çiftliklerine baskın yapınca ailesi ve tüm orman topluluğu büyük bir maceraya atılır.",
        "cast": ["George Clooney", "Meryl Streep", "Jason Schwartzman", "Bill Murray", "Willem Dafoe"],
    },
    1096: {
        "overview": "1947 Brooklyn'inde genç bir yazar, Nazi toplama kampından kurtulan Polonyalı Sophie'nin trajik geçmişi ve tutku dolu fırtınalı ilişkisine tanıklık eder.",
        "cast": ["Meryl Streep", "Kevin Kline", "Peter MacNicol", "Rita Karin", "Stephen D. Newman"],
    },
    5902: {
        "overview": "Bir kitabı senaryoya uyarlamaya çalışırken yazar tıkanıklığı yaşayan Charlie Kaufman, kendi hayatını ve takıntılarını senaryonun içine dahil etmeye başlar.",
        "cast": ["Nicolas Cage", "Meryl Streep", "Chris Cooper", "Tilda Swinton", "Cara Seymour"],
    },
    1955: {
        "overview": "Eşi evi terk edince küçük oğlu Billy'nin bakımını tek başına üstlenmek zorunda kalan Ted Kramer, babalığı yeni öğrenmişken zorlu bir velayet davasıyla yüzleşir.",
        "cast": ["Dustin Hoffman", "Meryl Streep", "Jane Alexander", "Justin Henry", "Howard Duff"],
    },
    5992: {
        "overview": "Üç farklı dönemde yaşayan üç kadının hayatı, Virginia Woolf'un 'Mrs. Dalloway' romanının yarattığı duygusal yankılarla birbirine bağlanır.",
        "cast": ["Meryl Streep", "Julianne Moore", "Nicole Kidman", "Ed Harris", "Toni Collette"],
    },
    1959: {
        "overview": "20. yüzyıl başında Kenya'da kahve çiftliği işleten Danimarkalı yazar Karen Blixen, özgür ruhlu bir avcıyla tutkulu ve unutulmaz bir aşk yaşar.",
        "cast": ["Meryl Streep", "Robert Redford", "Klaus Maria Brandauer", "Michael Kitchen", "Malick Bowens"],
    },
    45720: {
        "overview": "Gazetecilik hayalleri kuran genç Andy Sachs, New York'un en prestijli moda dergisinin acımasız genel yayın yönetmeni Miranda Priestly'nin asistanı olur.",
        "cast": ["Meryl Streep", "Anne Hathaway", "Emily Blunt", "Stanley Tucci", "Simon Baker"],
    },
    # --- Scarlett Johansson ---
    6711: {
        "overview": "Tokyo'da bir otelde yolları kesişen yaşlanan bir film yıldızı ile kendini yalnız hisseden genç bir kadın, yabancı bir şehirde derin ve beklenmedik bir bağ kurar.",
        "cast": ["Bill Murray", "Scarlett Johansson", "Giovanni Ribisi", "Anna Faris", "Fumihiro Hayashi"],
    },
    106920: {
        "overview": "Yakın gelecekte yalnız bir mektup yazarı olan Theodore, son derece zeki ve duygusal bir yapay zeka işletim sistemi olan Samantha ile benzersiz bir ilişki geliştirir.",
        "cast": ["Joaquin Phoenix", "Scarlett Johansson", "Amy Adams", "Rooney Mara", "Olivia Wilde"],
    },
    89745: {
        "overview": "Dünya'yı tehdit eden uzaylı istilasına karşı S.H.I.E.L.D. direktörü Nick Fury, Iron Man, Captain America, Thor, Hulk ve Black Widow'u tek bir ekipte toplar.",
        "cast": ["Robert Downey Jr.", "Chris Evans", "Scarlett Johansson", "Mark Ruffalo", "Chris Hemsworth"],
    },
    110102: {
        "overview": "Modern dünyaya alışmaya çalışan Steve Rogers, Black Widow ve Falcon ile birlikte S.H.I.E.L.D. içindeki dev bir komployu ve gizemli Kış Askeri'ni ortaya çıkarır.",
        "cast": ["Chris Evans", "Scarlett Johansson", "Sebastian Stan", "Anthony Mackie", "Samuel L. Jackson"],
    },
    122920: {
        "overview": "Süper kahramanların hükümet denetimine alınması konusunda yaşanan görüş ayrılığı, Avengers ekibini Captain America ve Iron Man liderliğinde ikiye böler.",
        "cast": ["Chris Evans", "Robert Downey Jr.", "Scarlett Johansson", "Sebastian Stan", "Anthony Mackie"],
    },
    4641: {
        "overview": "Liseden yeni mezun olan alaycı iki yakın arkadaş Enid ve Rebecca, yetişkinliğe adım atarken hayattaki yerlerini ve ilişkilerini sorgular.",
        "cast": ["Thora Birch", "Scarlett Johansson", "Steve Buscemi", "Brad Renfro", "Illeana Douglas"],
    },
    41285: {
        "overview": "Eski bir tenis eğitmeni olan Chris Wilton, Londra'nın varlıklı bir ailesine katılır ancak nişanlısının kardeşinin sevgilisine kapılınca tehlikeli seçimlerle yüzleşir.",
        "cast": ["Jonathan Rhys Meyers", "Scarlett Johansson", "Emily Mortimer", "Matthew Goode", "Brian Cox"],
    },
}


# 10 prominent actors mapped to their verified MovieLens movieIds.
PROMINENT_ACTORS: list[dict] = [
    {
        "name": "Leonardo DiCaprio",
        "known_for": "Drama, Gerilim, Bilim Kurgu",
        "movie_ids": [48516, 79132, 74458, 99114, 5989, 106782, 139385, 49530, 1721],
    },
    {
        "name": "Tom Hanks",
        "known_for": "Drama, Savaş, Animasyon",
        "movie_ids": [356, 3147, 2028, 78499, 105504, 1, 150, 4022],
    },
    {
        "name": "Robert De Niro",
        "known_for": "Suç, Drama, Biyografi",
        "movie_ids": [1221, 1213, 1228, 111, 1227, 6, 16, 1263],
    },
    {
        "name": "Brad Pitt",
        "known_for": "Gerilim, Suç, Drama",
        "movie_ids": [2959, 4011, 68157, 32, 47, 148626, 89492, 4963],
    },
    {
        "name": "Morgan Freeman",
        "known_for": "Drama, Suç, Aksiyon",
        "movie_ids": [318, 58559, 1242, 1266, 47, 33794, 30707, 1962],
    },
    {
        "name": "Al Pacino",
        "known_for": "Suç, Drama, Gerilim",
        "movie_ids": [858, 1221, 6, 3362, 4262, 3735, 1466, 431],
    },
    {
        "name": "Christian Bale",
        "known_for": "Aksiyon, Gerilim, Drama",
        "movie_ids": [58559, 54997, 48780, 91529, 8950, 148626, 4103, 33794, 3535],
    },
    {
        "name": "Johnny Depp",
        "known_for": "Macera, Fantastik, Drama",
        "movie_ids": [1884, 6539, 337, 1466, 56757, 2291, 235, 8970],
    },
    {
        "name": "Meryl Streep",
        "known_for": "Drama, Komedi, Romantik",
        "movie_ids": [1244, 72226, 1096, 5902, 1955, 1263, 5992, 1959, 45720],
    },
    {
        "name": "Scarlett Johansson",
        "known_for": "Drama, Bilim Kurgu, Aksiyon",
        "movie_ids": [6711, 48780, 106920, 89745, 110102, 122920, 4641, 41285],
    },
]

_ACTORS_BY_NAME: dict[str, dict] = {a["name"]: a for a in PROMINENT_ACTORS}


def get_prominent_actors() -> list[dict]:
    """Return the list of 10 prominent actors."""
    return list(PROMINENT_ACTORS)


def get_local_movie_metadata(movie_id: int) -> Optional[dict]:
    """Return local plot summary and cast for a movieId if available."""
    meta = MOVIE_METADATA.get(int(movie_id))
    return dict(meta) if meta is not None else None


def _has_tmdb_key() -> bool:
    return bool((os.getenv("TMDB_API_KEY") or "").strip())


def _try_enrich_with_tmdb(title: str, year: Optional[int]) -> Optional[dict]:
    """Optionally enrich metadata from TMDB only when TMDB_API_KEY is configured."""
    if not _has_tmdb_key():
        return None
    try:
        return fetch_movie_details(title, year)
    except Exception:
        return None


def _format_genres_text(genres) -> str:
    if isinstance(genres, (list, tuple)):
        return ", ".join(str(g) for g in genres)
    return str(genres).replace("|", ", ")


def get_actor_top_movies(
    actor_name: str,
    movies_df: pd.DataFrame,
    ratings_stats: Optional[pd.DataFrame] = None,
    top_n: int = 5,
    use_tmdb: bool = False,
) -> list[dict]:
    """Return an actor's top `top_n` highest-rated films sorted by rating from ratings.csv.

    Each returned item contains movieId, title, display_title, year, genres,
    avg_rating, rating_count, overview (plot summary), cast, and poster_url.
    """
    actor = _ACTORS_BY_NAME.get(actor_name)
    if actor is None or movies_df is None or movies_df.empty or top_n <= 0:
        return []

    if ratings_stats is None:
        ratings_stats = load_dataset_ratings_stats()

    movie_ids = actor["movie_ids"]
    actor_movies = movies_df[movies_df["movieId"].isin(movie_ids)][
        ["movieId", "title", "year", "genres"]
    ].copy()
    if actor_movies.empty:
        return []

    if ratings_stats is not None and not ratings_stats.empty:
        merged = actor_movies.merge(
            ratings_stats[["movieId", "avg_rating", "rating_count"]],
            on="movieId",
            how="left",
        )
    else:
        merged = actor_movies.copy()
        merged["avg_rating"] = 0.0
        merged["rating_count"] = 0

    merged["avg_rating"] = merged["avg_rating"].fillna(0.0).astype(float)
    merged["rating_count"] = merged["rating_count"].fillna(0).astype(int)
    merged["_title_sort"] = merged["title"].astype(str).str.lower()

    ranked = (
        merged.sort_values(
            by=["avg_rating", "rating_count", "_title_sort"],
            ascending=[False, False, True],
        )
        .head(top_n)
    )

    results: list[dict] = []
    for _, row in ranked.iterrows():
        mid = int(row["movieId"])
        raw_title = str(row["title"])
        year_val = int(row["year"]) if pd.notna(row["year"]) else None
        local_meta = MOVIE_METADATA.get(mid, {})
        tmdb_meta = _try_enrich_with_tmdb(raw_title, year_val) if use_tmdb else None

        overview = local_meta.get("overview") or (
            tmdb_meta.get("overview") if tmdb_meta else None
        ) or "Bu film için özet bilgisi bulunamadı."

        cast = list(local_meta.get("cast") or [])
        if not cast and tmdb_meta:
            cast = list(tmdb_meta.get("cast") or [])

        results.append(
            {
                "movieId": mid,
                "title": raw_title,
                "display_title": normalize_display_title(raw_title),
                "year": year_val,
                "genres": _format_genres_text(row["genres"]),
                "avg_rating": round(float(row["avg_rating"]), 2),
                "rating_count": int(row["rating_count"]),
                "overview": overview,
                "cast": cast,
                "poster_url": tmdb_meta.get("poster_url") if tmdb_meta else None,
            }
        )

    return results
