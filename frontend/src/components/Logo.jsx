import iconDark from "../assets/icon-dark.png";
import iconLight from "../assets/icon-light.png";
import logoDark from "../assets/logo-dark.png";
import logoLight from "../assets/logo-light.png";

/** Shows the picture made for the current mode. The dark one has a brighter head. */
function Themed({ dark, light, alt, className }) {
  return (
    <>
      <img src={dark} alt={alt} className={`${className} light:hidden`} />
      <img src={light} alt={alt} className={`${className} not-light:hidden`} />
    </>
  );
}

/** The simple head, next to the site name. The name is read out, so the picture is not. */
export const SiteIcon = ({ className }) => (
  <Themed dark={iconDark} light={iconLight} alt="" className={className} />
);

/** The detailed head with NSDX on the collar, for large sizes. */
export const SiteLogo = ({ className }) => (
  <Themed
    dark={logoDark}
    light={logoLight}
    alt="NeuroScanDX logo: a head with a network inside, three points marked in orange"
    className={className}
  />
);
