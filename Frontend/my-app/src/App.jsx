import { useState } from 'react'
import WolvixHero from './Components/Hero'
import AgentsSection from './Components/Feature'
import WhyGeoMatters from './Components/Section'
import FaqSection from './Components/Faq'
import WhoItsFor from './Components/Who'
import Footer from './Components/Footer'
import { GlobalStyles } from "@mui/material";


function App() {
  const [count, setCount] = useState(0)

  return (
    <>
    <GlobalStyles styles={{ html: { scrollBehavior: "smooth" } }} />

       <WolvixHero/>
       <WhyGeoMatters/>
       <AgentsSection/>
       <WhoItsFor/>
       <FaqSection/>
       <Footer/>

    </>
  )
}

export default App
